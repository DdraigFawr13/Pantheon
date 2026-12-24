"""New plays, nine affinities from Flame to Beast (MF7.S2, D-216; docs/specs/pathfinder.md).

What stops a foe here for a turn at a time (slowed, in the ball, hit by a snowball) makes its attack nothing
by `blow`, not by a condition: the rule leaves the foe turns of its own, so none is locked.
Lift and Drop, which leaves none, goes through `put`.
"""

from __future__ import annotations

from pantheon.engine import companion
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import has_effect
from pantheon.engine.own.joined import Joined
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Check,
    Found,
    Later,
    Turn,
    can_stop,
    fight_of,
    lose,
    mend,
    note,
    put,
    remember,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

BURNING, BLINDED, LIFTED, PRONE = "burning", "blinded", "lifted", "prone"
SLOWED = "slowed_on"  # On a foe: the exchange in which Slow Down took hold.
SNOWED = "snowed"  # On a foe: the exchange in which its attack misses.
BALL, CARRIED = "water_ball", "in_the_ball"  # The ball's last exchange; on a foe, the last it was carried in.
CLOUD, AIMED = "storm_cloud", "lightning_at"  # The cloud's last exchange, and the foe chosen.
THROWN = "thrown_up"  # On a foe: Lift and Drop has it in the air, so it falls hard.
ENTERED, INSIDE, COMING_OUT = "stone_entered", "stone_inside", "stone_ready"
SHARP = "razor_edge"
ATE = "ate_a_berry"  # The exchange in which one was eaten.
BERRIES, ANIMAL, CHOSEN = "berries", "animal", "chosen"  # Kept between fights.
SELF = ("", "self", "me", "myself")
ANIMALS = {"cat": "stealth", "hawk": "perception", "goat": "athletics", "dog": "survival"}


def _turns(n: int) -> str:
    return f"{n} turn{'s' if n != 1 else ''}"


def _hits_hard(state: GameState, data: GameData, foe: Foe) -> int:
    """How much damage the foe's shown move does, before anything of the character's."""
    if has_effect(data, foe, "no_blow"):
        return 0
    shown = next(i.damage_percent for i in data.combat.intents if i.id == foe.intent)
    return shown * data.combat.threats[foe.threat].damage_percent


class SmokeBurst(Joined):
    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        return None if foe.conditions.get(BURNING) else f"{row.name} needs a burning foe; {foe.name} isn't"

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.foe.conditions.get(BURNING):
            out = {"foe": blow.foe.id, "name": blow.foe.name, "condition": BURNING}
            sim.emit("condition_ended", out)
        turns = row.params["exchanges"]
        tag = f"{row.name}: {BLINDED} ({turns})"
        return [
            f"{blow.foe.name} stops burning.",
            *(put(sim, f, BLINDED, turns, tag) for f in fight_of(sim.state).reachable),
        ]


class SlowDown(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        note(sim, SLOWED, fight_of(sim.state).exchange, blow.foe)
        return [f"{blow.foe.name} slows down: it can't attack on the next turn."]

    def _turn(self, state: GameState, row: OwnThing, foe: Foe) -> int:
        """Which turn of the slowness this is, from 1; 0 for none."""
        since = foe.own.get(SLOWED)
        turn = fight_of(state).exchange - since if since is not None else 0
        return turn if turn <= row.params["elite" if foe.threat == "elite" else "turns"] else 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._turn(state, row, foe) % 2 else percent

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        slow = [f for f in fight_of(sim.state).standing if self._turn(sim.state, row, f) % 2]
        return [f"{f.name} is too slow to attack." for f in slow if _hits_hard(sim.state, sim.rules.data, f)]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        turn = self._turn(state, row, foe)
        most = row.params["elite" if foe.threat == "elite" else "turns"]
        now = "can't attack this turn" if turn % 2 else "can attack this turn"
        return {f"slowed down, {now}": most - turn + 1} if turn else {}


class Snowball(Joined):
    def aims(self, skill: Skill) -> bool:
        return True

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        fight = fight_of(sim.state)
        foe = next((f for f in fight.standing if f.id == act.target), None)
        if foe is None or act.skill is None or act.skill.id != row.id:
            return []
        note(sim, SNOWED, fight.exchange, foe)
        return [f"{foe.name} gets the snowball in the face: its attack this turn misses the character."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(SNOWED) == fight_of(state).exchange else percent

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return (
            f"The snowball hits {target} in the face. It makes them laugh or makes them angry, as fits them."
        )


class WaterBall(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, BALL, fight_of(sim.state).exchange + row.params["turns"])
        return ["A ball of water rolls into the fight."]

    def _left(self, state: GameState) -> int:
        last = fight_of(state).own.get(BALL)
        return max(0, last - fight_of(state).exchange + 1) if last is not None else 0

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        """It takes the foe about to do the most damage, before the player chooses a move."""
        fight, data = fight_of(sim.state), sim.rules.data
        free = [f for f in fight.reachable if f.own.get(CARRIED) != fight.exchange - 1]
        if self._left(sim.state) and free:
            foe = max(free, key=lambda f: _hits_hard(sim.state, data, f))
            tag = f"The ball of water picks up {foe.name}: it can't attack on the next turn"
            note(sim, CARRIED, fight.exchange, foe, tag)

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(CARRIED) == fight_of(state).exchange else percent

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        fight = fight_of(sim.state)
        return [
            f"{f.name} is in the ball of water and can't attack."
            for f in fight.standing
            if f.own.get(CARRIED) == fight.exchange
        ]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        inside = foe.own.get(CARRIED) == fight_of(state).exchange
        return {"in the ball of water, can't attack": 1} if inside else {}

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"{row.name}: {_turns(left)}"] if left else []


class CallLightning(Joined):
    def aims(self, skill: Skill) -> bool:
        return True

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, CLOUD, fight_of(sim.state).exchange + row.params["turns"] - 1)
        return ["A storm cloud gathers over the fight."]

    def _left(self, state: GameState) -> int:
        last = fight_of(state).own.get(CLOUD)
        return max(0, last - fight_of(state).exchange + 1) if last is not None else 0

    def _strikes(self, state: GameState, row: OwnThing) -> bool:
        """Whether this turn is one of those that end with lightning: the second and the fourth."""
        left, turns = self._left(state), row.params["turns"]
        return left > 0 and (turns - left + 1) % row.params["every"] == 0

    def _aim(self, state: GameState) -> Foe | None:
        """The foe last chosen; once it is gone, the first within reach."""
        fight = fight_of(state)
        chosen = fight.own_words.get(AIMED)
        return next((f for f in fight.reachable if f.id == chosen), next(iter(fight.reachable), None))

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if self._left(sim.state) and any(f.id == act.target for f in fight_of(sim.state).reachable):
            note(sim, AIMED, act.target)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        foe = self._aim(sim.state)
        if self._strikes(sim.state, row) and "attack" not in turn.acts and foe is not None:
            lose(sim, foe, row.params["hits"], "lightning")

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left, foe = self._left(state), self._aim(state)
        at = f", lightning at {foe.name} this turn if you don't attack" if foe is not None else ""
        return [f"{row.name}: {_turns(left)}{at if self._strikes(state, row) else ''}"] if left else []


class LiftAndDrop(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not can_stop(sim, blow.foe):
            begun = blow.foe.hits_left
            lose(sim, blow.foe, row.params["hits"], row.name)
            down = row.params["prone"] + 1  # This exchange's tick takes one off.
            fell = begun and not blow.foe.hits_left
            return [] if fell else [put(sim, blow.foe, PRONE, down, f"{row.name}: {PRONE} ({down})")]
        turns = row.params["exchanges"]
        note(sim, THROWN, 1, blow.foe)
        return [put(sim, blow.foe, LIFTED, turns, f"{row.name}: up in the air ({turns})")]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        down = [f for f, c in found.ended if c == LIFTED and f.hits_left and f.own.get(THROWN)]
        for foe in down:
            note(sim, THROWN, None, foe)
            lose(sim, foe, row.params["hits"], "the fall")
        turns = row.params["prone"]
        return [Later(f, PRONE, turns, f"{row.name}: {PRONE} ({turns})") for f in down if f.hits_left]


class StepIntoStone(Joined):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        fight = fight_of(state)
        since = fight.own.get(ENTERED)
        if since is None or 0 < fight.exchange - since < row.params["turns"]:
            return None
        return f"{row.name} works once a fight, for {_turns(row.params['turns'])} in a row at most"

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        fight = fight_of(sim.state)
        if act.kind == "attack":
            note(sim, COMING_OUT, None)  # Hit or miss, it was the first.
        if act.skill is None or act.skill.id != row.id:
            return []
        if fight.own.get(ENTERED) is None:
            note(sim, ENTERED, fight.exchange)
        note(sim, INSIDE, fight.exchange)
        note(sim, COMING_OUT, 1)
        return ["The character is inside the stone, where no attack can reach."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if fight_of(state).own.get(INSIDE) == fight_of(state).exchange else percent

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if fight_of(state).own.get(COMING_OUT) else []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        up, more = fight_of(state).own.get(COMING_OUT), row.params["hits"]
        return [f"{row.name}: your next attack does {more} more hit"] if up else []

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return "The character steps into the stone. For up to an hour nobody can find or reach them there."


class RazorEdge(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, SHARP, 1)
        return ["The character's edge is razor sharp for the rest of the fight."]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.best and blow.hits and not blow.felled and fight_of(sim.state).own.get(SHARP):
            lose(sim, blow.foe, row.params["hits"], row.name)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        more = f"{row.name}: your best result on an attack does {row.params['hits']} more hit"
        return [more] if fight_of(state).own.get(SHARP) else []


class HealingBerries(Joined):
    on_top = True

    def _held(self, state: GameState, row: OwnThing) -> int:
        return int(state.skill_notes.get(row.id, {}).get(BERRIES, 0))

    def _ally(self, state: GameState, target: str) -> bool:
        ally = state.fight.ally if state.fight is not None else None
        return ally is not None and target.strip().lower() in (ally.name.lower(), "companion")

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        fight, mine = state.fight, target.strip().lower() in SELF
        if not self._held(state, row):
            return f"no berries are left; {row.params['berries']} grow at the next full rest"
        if fight is not None and fight.own.get(ATE) == fight.exchange:
            return "one berry has been eaten this turn; the next can be eaten on the next turn"
        if mine and not state.mendable:
            return (
                "nothing can heal the character now"
                if state.wounds
                else "HP is full; a berry would do nothing"
            )
        if mine or fight is None:
            return None
        ally = fight.ally
        if ally is None or not self._ally(state, target):
            return "in a fight, target self or the companion"
        if not ally.hits_left:
            return f"{ally.name} is down"
        full = ally.hits_left >= companion.full_hits(data, ally)
        return f"{ally.name} has every hit" if full else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        state = sim.state
        left = self._held(state, row) - 1
        remember(sim, row, f"{row.name}: {left} left", berries=left or None)
        if state.fight is not None:
            note(sim, ATE, state.fight.exchange)
        if target.strip().lower() in SELF:
            healed = mend(sim, -(-state.max_hp * row.params["heal"] // 100), row.name)
            return f"The character eats a berry and gets back {healed} HP, to {state.hp}. {left} left."
        if state.fight is not None and state.fight.ally is not None:
            name = state.fight.ally.name
            words = f"{name} gets back 1 hit"
            part = {"skill": row.id, "by": row.name, "name": name, "part": "mend", "hits": 1, "words": words}
            sim.emit("ally_part", part)
            return f"{words} from a berry. {left} left."
        return f"{target} eats a berry, and it heals them a little. {left} left."

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        grown = row.params["berries"]
        if self._held(sim.state, row) != grown:
            remember(sim, row, f"{row.name}: {grown} have grown", berries=grown)

    def lasts(self, state: GameState, row: OwnThing) -> str:
        return f"Berries left: {self._held(state, row)}."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._held(state, row)
        return [f"{row.name}: {left} left"] if left else []


class AnimalGift(Joined):
    def _animal(self, state: GameState, row: OwnThing) -> str | None:
        found = state.skill_notes.get(row.id, {}).get(ANIMAL)
        return str(found) if found is not None else None

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        if target.strip().lower() not in ANIMALS:
            return f"target one of these animals: {', '.join(ANIMALS)}"
        if state.skill_notes.get(row.id, {}).get(CHOSEN):
            return "the next animal can be chosen after the next full rest"
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        animal = target.strip().lower()
        kind = ANIMALS[animal].capitalize()
        said = f"{row.name}: the {animal}, {row.params['bonus']} more chances in 100 on {kind} rolls"
        remember(sim, row, said, animal=animal, chosen=1)
        return f"{said}, until the character chooses another."

    def rested(self, sim: Simulation, row: OwnThing) -> None:
        if sim.state.skill_notes.get(row.id, {}).get(CHOSEN):
            remember(sim, row, chosen=None)

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        animal = self._animal(state, row)
        return row.params["bonus"] if animal is not None and ANIMALS[animal] == check.category else 0

    def lasts(self, state: GameState, row: OwnThing) -> str:
        animal = self._animal(state, row)
        return (
            f"Animal now: {animal}, for {ANIMALS[animal].capitalize()}."
            if animal
            else "No animal chosen yet."
        )


RULES: dict[str, Joined] = {  # By skill id.
    "smoke_burst": SmokeBurst(),
    "slow_down": SlowDown(),
    "y_snowball": Snowball(),
    "water_ball": WaterBall(),
    "call_lightning": CallLightning(),
    "lift_and_drop": LiftAndDrop(),
    "step_into_stone": StepIntoStone(),
    "razor_edge": RazorEdge(),
    "healing_berries": HealingBerries(),
    "animal_gift": AnimalGift(),
}
