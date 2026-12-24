"""Joined skills, the first ten (MF7.S6, D-216; docs/specs/pathfinder.md). Pillar of Fire needs only its
effect rows. A blow that one of these makes miss is rolled for on the `world` stream, as the ground's are."""

from __future__ import annotations

from pantheon.engine import trust
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import HELD, hits_after_modifiers, skill_affinities
from pantheon.engine.own.joined import SUNDERED, Joined
from pantheon.engine.own.parts import (
    Blow,
    Check,
    Found,
    Later,
    Turn,
    fight_of,
    heal,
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

BURNING, BLINDED, PRONE, TURNED, LIFTED = "burning", "blinded", "prone", "turned", "lifted"
BLIZZARD = "blizzard"  # On the fight: the last exchange it blows in.
MISSED = "blizzard_missed"  # On a foe: the exchange in which the blizzard took its blow.
SHARED = "shared_life"  # On a foe: the last exchange in which healing costs it a hit.
HEALED = "shared_life_healed"  # On the fight: the first of two moves healed the character.
GROUNDED = "tornado"  # On the fight: the exchange in which the character can't guard.
ORDER = "hidden_order"  # On a foe: `GIVEN`, then `OBEYED` from its blow to the exchange's end.
GIVEN, OBEYED = 1, 2
BLACK = "black_fire"  # On a foe, while the fire that Black Fire lit burns.
DEAD = ("death", "spirit")  # The affinity of a foe that is one of the dead, or a spirit.


def _left(last: int | None, state: GameState) -> int:
    """The turns left up to this exchange, the one now played too."""
    return max(0, last - fight_of(state).exchange + 1) if last is not None else 0


def _turns(n: int) -> str:
    return f"{n} turn{'' if n == 1 else 's'}"


def _misses(sim: Simulation, foe: Foe, one_in: int, why: str) -> str | None:
    """Whether this blow misses the character, rolled for: the words, or None if it does not."""
    if sim.rng.roll("world", one_in) != 1:
        return None
    sim.emit("blow_strayed", {"foe": foe.id, "name": foe.name, "tag": f"{foe.name} misses {why}"})
    return f"{foe.name} misses {why}."


class Blizzard(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, BLIZZARD, fight_of(sim.state).exchange + row.params["turns"] - 1)
        return ["A blizzard hides everyone from everyone."]

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        blows = state.fight is not None and _left(state.fight.own.get(BLIZZARD), state) > 0
        return -row.params["penalty"] if blows and check.move == "attack" else 0

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        fight = fight_of(sim.state)
        if not _left(fight.own.get(BLIZZARD), sim.state):
            return None
        said = _misses(sim, foe, row.params["one_in"], "in the blizzard")
        if said is not None:
            note(sim, MISSED, fight.exchange, foe)
        return said

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        fight, turns = fight_of(sim.state), row.params["holds"]
        lost = [f for f in fight.standing if f.own.get(MISSED) == fight.exchange]
        return [Later(f, HELD, turns, f"{row.name}: {HELD} ({turns})") for f in lost]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = _left(fight_of(state).own.get(BLIZZARD), state)
        return [f"{row.name}: {_turns(left)}"] if left else []


class ScaldingSteam(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        words, turns = [], row.params["blind"]
        for foe in fight_of(sim.state).reachable:
            if foe.conditions.get(BURNING, 0) > 0:
                put_out = {"foe": foe.id, "name": foe.name, "condition": BURNING}
                sim.emit("condition_ended", put_out)
                lose(sim, foe, row.params["hits"], row.name)
            else:
                words.append(put(sim, foe, BLINDED, turns, f"{row.name}: {BLINDED} ({turns})"))
        return words


class SharedLife(Joined):
    """Any healing counts, from a skill, a path or an item. It is read once the turn's own healing is done."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        for foe in fight_of(sim.state).foes:
            note(sim, SHARED, None, foe)
        note(sim, SHARED, fight_of(sim.state).exchange + row.params["turns"], blow.foe)
        return [f"{blow.foe.name}'s life is tied to the character's: healing costs it."]

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        if _healed(sim):
            mark(sim, HEALED)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        tied = [f for f in fight_of(sim.state).standing if _left(f.own.get(SHARED), sim.state)]
        for foe in tied if marked(sim.state, HEALED) or _healed(sim) else ():
            lose(sim, foe, row.params["hits"], row.name)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = _left(foe.own.get(SHARED), state)
        return {"shared life": left} if left else {}


def _healed(sim: Simulation) -> bool:
    """Whether the character has healed since the last exchange ended, or the fight began."""
    for type_, p in reversed(sim.events):
        if type_ in ("exchange_ended", "fight_started"):
            break
        if type_ == "effect_applied" and p["kind"] == "heal" and p["amount"] > 0:
            return True
    return False


class CarryAVoice(Joined):
    """It comes before the turn's own move, by a plain `extra_move`."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "you are already on your second move" if fight_of(state).extra_move else None

    def aims(self, skill: Skill) -> bool:
        return True

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        foe = next(f for f in fight_of(sim.state).reachable if f.id == target)
        turns = row.params["exchanges"]
        return [put(sim, foe, TURNED, turns, f"{row.name}: turned round ({turns})")]

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        person = trust.find(state, target)
        if person is None:
            return f"{target} is not someone the character has met"
        if person.gone:
            return trust.out_of_reach(person)
        used = state.skill_notes.get(row.id, {}).get("day")
        return f"{row.name} works once a day outside a fight" if used == state.day else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        person = trust.known(sim.state, target)
        remember(sim, row, f"{row.name}: a minute with {person.name}", day=sim.state.day)
        return f"For one minute the character and {person.name} hear each other as if side by side."


class PeaceToTheDead(Joined):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        if skill is None or skill.id != row.id:
            return []
        p = row.params
        more = min(p["most"], sum(f.hits_left <= 0 and not f.settled for f in fight_of(state).foes))
        # The dead are weak to light, which is that 1 more already.
        weak = hits_after_modifiers(data, foe, skill, 1, skill_affinities(state, data, skill))[1] == "weak"
        more += p["dead"] if foe.affinity in DEAD and not weak else 0
        return [Spend(row.name, "", 0, more)] if more else []


class WakeTheStone(Joined):
    """The guard is a plain `body` (MP2.S11)."""

    def won(self, sim: Simulation, row: OwnThing) -> None:
        body = fight_of(sim.state).body
        if body is not None and body.effect == f"own_mf7_{row.id}":
            heal(sim, row.params["heal"], row.name, skill=True)

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return f"The stone wakes and answers one question, truly, from what it has seen and heard: {target}."


class Tornado(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        fight, p = fight_of(sim.state), row.params
        note(sim, GROUNDED, fight.exchange + 1)
        words = []
        for foe in fight.reachable:
            words.append(put(sim, foe, LIFTED, p["exchanges"], f"{row.name}: in the air ({p['exchanges']})"))
            for landing in (PRONE, SUNDERED):  # As it comes down, on the next turn.
                put(sim, foe, landing, p["open"], f"{row.name}: {landing} ({p['open']})")
        return words

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        down = fight_of(state).own.get(GROUNDED) == fight_of(state).exchange
        return (
            "you have just come down from the tornado and can't guard this turn"
            if (down and move == "guard")
            else None
        )

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        down = fight_of(state).own.get(GROUNDED) == fight_of(state).exchange
        return [f"{row.name}: you can't guard this turn"] if down else []


class HiddenOrder(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        note(sim, ORDER, GIVEN, blow.foe)
        return [f"{blow.foe.name} has an order it does not know of."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if foe.own.get(ORDER) != GIVEN:
            return None
        note(sim, ORDER, OBEYED, foe)
        return f"{foe.name} obeys the order and turns its attack from the character."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """What it struck loses its hit with the exchange's others, once every blow has been counted."""
        for foe in [f for f in fight_of(sim.state).foes if f.own.get(ORDER) == OBEYED]:
            note(sim, ORDER, None, foe)
            near = [f for f in fight_of(sim.state).reachable if f is not foe] or [foe]
            lose(sim, near[0], row.params["hits"], f"{foe.name}'s own attack")

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"hidden order": GIVEN} if foe.own.get(ORDER) else {}

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        remember(sim, row, f"{row.name}: {target}", order=target)
        return f"The order waits for its word, and is gone once it is obeyed or another is given: {target}."


class BlackFire(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        turns = row.params["exchanges"]
        said = put(sim, blow.foe, BURNING, turns, f"{row.name}: {BURNING} ({turns})")
        if blow.foe.conditions.get(BURNING, 0) > 0:  # Nothing burns on wet ground.
            note(sim, BLACK, 1, blow.foe)
        return [said]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not (foe.own.get(BLACK) and foe.conditions.get(BURNING, 0) > 0):
            return None
        return _misses(sim, foe, row.params["one_in"], "in the dark of the black fire")

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        for foe, condition in found.ended:
            if condition == BURNING:
                note(sim, BLACK, None, foe)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = foe.conditions.get(BURNING, 0) if foe.own.get(BLACK) else 0
        return {"black fire": left} if left else {}


RULES: dict[str, Joined] = {  # By skill id.
    "blizzard": Blizzard(),
    "scalding_steam": ScaldingSteam(),
    "shared_life": SharedLife(),
    "carry_a_voice": CarryAVoice(),
    "peace_to_the_dead": PeaceToTheDead(),
    "wake_the_stone": WakeTheStone(),
    "tornado": Tornado(),
    "hidden_order": HiddenOrder(),
    "black_fire": BlackFire(),
}
