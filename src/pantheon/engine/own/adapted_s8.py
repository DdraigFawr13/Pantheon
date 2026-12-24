"""New Rares, nine affinities from Flame to Beast (MF7.S8, D-216; docs/specs/pathfinder.md).

A turn that a rule lasts to is kept as the exchange it ends in, the one now played too, and `_left` counts
from there. What goes by chance is rolled on the `world` stream, as the ground's is.
"""

from __future__ import annotations

from pantheon.engine import bestiary, rifts, settle
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import guarding, has_effect
from pantheon.engine.own.joined import SUNDERED, Joined
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Found,
    Later,
    Turn,
    burn,
    chosen,
    fight_of,
    lose,
    note,
    put,
    remember,
)
from pantheon.engine.state import UNDER, UNHEALED, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

BURNING, WINDED, PRONE, DISARMED = "burning", "winded", "prone", "disarmed"
ONE, EVERY = "one", "every"  # Where the breath goes.
FIRE = "body_of_fire"  # On the fight: the last turn of each of these.
WHITE = "whiteout"
PULLS = "pull_them_under"
BLADES = "wall_of_blades"
TREES = "wake_the_trees"
STRUCK = "whiteout_struck"  # On a foe: the attacks of others that hit it this turn.
RIDDEN = "ride_the_lightning"  # On the fight: the turn no attack reaches the character in.
BALLS = "wandering_lightning"  # On the fight: the balls left.
AIRLESS = "take_the_air"  # On a foe: the turn it lost its breath in.
STONE = "turn_to_stone"  # On a foe: the turn it began to turn in.
ARMED = "arm_the_room"  # On the fight: the weapons get up.
LOST = "lost_its_weapon"  # On a foe: it has been disarmed in this fight.
WEAPON = "its_weapon"  # On a foe: its weapon is `UP`, or `DENTED`.
UP, DENTED = 1, 2  # Dented: it has taken its one attack, and fights on.
AIMED = "last_aimed_at"  # On the fight: the foe of the character's last move that had one.
TOLD = "trees_told"  # On the fight: what the trees are to do this turn.
DONE = "trees_did"  # On the fight: what they did last.
HELD_BACK = "held_by_trees"  # On a foe: the turn the trees hold it in.
COVER = "trees_cover"  # On the fight: the turn in which they take an attack.
GUARD, HOLD, HIT = "guard", "hold", "hit"
CAGE = "cage_of_thorns"  # On a foe: the last turn of the cage.
WAITS = "waits_in_cage"  # On a foe: the turn it waits in.
SHAPE = "shape"  # On the fight, and kept outside one: the creature's key.
CROSSED = "kin_attacked"  # On the fight: the character has attacked one of its kind.


def _left(last: int | None, state: GameState) -> int:
    """The turns left up to this exchange, the one now played too."""
    return max(0, last - fight_of(state).exchange + 1) if last is not None else 0


def snowing(state: GameState) -> bool:
    """Whether Whiteout sends every attack astray now."""
    return state.fight is not None and _left(state.fight.own.get(WHITE), state) > 0


def _turns(n: int) -> str:
    return f"{n} turn{'' if n == 1 else 's'}"


class _Lasting(Joined):
    """A rule that is at work on the whole fight for some turns, from the one it is cast in."""

    key = ""
    says = ""  # The words as it begins.

    def left(self, state: GameState) -> int:
        return _left(fight_of(state).own.get(self.key), state)

    def begin(self, sim: Simulation, row: OwnThing) -> list[str]:
        note(sim, self.key, fight_of(sim.state).exchange + row.params["turns"] - 1)
        return [self.says]

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        return self.begin(sim, row)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self.left(state)
        return [f"{row.name}: {_turns(left)}"] if left else []


class BreatheFire(Joined):
    def asks(self, skill: Skill) -> tuple[str, ...]:
        return ONE, EVERY

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        mine = skill is not None and skill.id == row.id and chosen(state, row.id) == ONE
        return [Spend(row.name, "", 0, row.params["hits"])] if mine else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if chosen(sim.state, row.id) != EVERY:
            return []
        turns = row.params["exchanges"]
        foes = fight_of(sim.state).reachable
        for foe in [f for f in foes if f is not blow.foe]:
            lose(sim, foe, 1, row.name)
        tag = f"{row.name}: {BURNING} ({turns})"
        return [put(sim, f, BURNING, turns, tag) for f in foes if f.hits_left]


class BodyOfFire(_Lasting):
    key = FIRE
    says = "The character is fire."

    def begin(self, sim: Simulation, row: OwnThing) -> list[str]:
        note(sim, UNHEALED, fight_of(sim.state).exchange + row.params["turns"] - 1)
        return super().begin(sim, row)

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        return "you can't guard while you are fire" if move == "guard" and self.left(state) else None

    def _burn(self, sim: Simulation, row: OwnThing, foe: Foe) -> list[str]:
        turns = row.params["burns"]
        if not foe.hits_left or foe.conditions.get(BURNING, 0) >= turns:
            return []
        return [put(sim, foe, BURNING, turns, f"{row.name}: {BURNING} ({turns})")]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        return self._burn(sim, row, blow.foe) if self.left(sim.state) else []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters if self.left(sim.state) else ():
            self._burn(sim, row, foe)

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return (
            "For one minute the character is fire. No hand, rope, chain or cage can hold them, and what they "
            "touch can catch fire."
        )


class Whiteout(_Lasting):
    key = WHITE
    says = "Snow hides everyone from everyone."

    def leads_astray(self, sim: Simulation, row: OwnThing, target: str | None) -> str | None:
        foes = fight_of(sim.state).reachable
        if not self.left(sim.state) or len(foes) < 2:
            return None
        return foes[sim.rng.roll("world", len(foes)) - 1].id

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if not self.left(sim.state):
            return None
        others = [f for f in fight_of(sim.state).reachable if f is not foe]
        at = sim.rng.roll("world", len(others) + 1 if others else 2) - 1
        if at == 0:
            return None
        if not others:
            sim.emit(
                "blow_strayed", {"foe": foe.id, "name": foe.name, "tag": f"{foe.name} misses in the snow"}
            )
            return f"{foe.name} attacks the empty snow."
        hit = others[at - 1]
        said = f"{foe.name} can't see, and hits {hit.name}"
        sim.emit("blow_strayed", {"foe": foe.id, "name": foe.name, "tag": said})
        note(sim, STRUCK, hit.own.get(STRUCK, 0) + 1, hit)
        return f"{said}."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Those hit by mistake lose their hits once every attack has been counted."""
        for foe in [f for f in fight_of(sim.state).foes if f.own.get(STRUCK)]:
            times = foe.own[STRUCK]
            note(sim, STRUCK, None, foe)
            lose(sim, foe, times * row.params["hits"], "an attack in the snow")


class PullThemUnder(_Lasting):
    key = PULLS
    says = "The ground under the foes is deep water now."

    def _pull(self, sim: Simulation, foe: Foe) -> str:
        said = f"{foe.name} is pulled under water"
        note(sim, UNDER, 1, foe, said)
        return f"{said}: it can't attack or be hurt until it comes up."

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        return [*self.begin(sim, row), self._pull(sim, blow.foe)]

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        """One more, the foe about to do the most damage, before the player chooses a move."""
        foes = fight_of(sim.state).reachable
        if self.left(sim.state) and foes:
            self._pull(sim, max(foes, key=lambda f: _hits_hard(sim.state, sim.rules.data, f)))

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self.left(sim.state) != 1:
            return
        for foe in [f for f in fight_of(sim.state).standing if f.under]:
            note(sim, UNDER, None, foe)
            lose(sim, foe, row.params["hits"], "the water")

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"under water, out of reach": self.left(state)} if foe.under else {}


def _hits_hard(state: GameState, data: GameData, foe: Foe) -> int:
    """How much damage the foe's shown move does, before anything of the character's."""
    if has_effect(data, foe, "no_blow"):
        return 0
    shown = next(i.damage_percent for i in data.combat.intents if i.id == foe.intent)
    return shown * data.combat.threats[foe.threat].damage_percent


class RideTheLightning(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, RIDDEN, fight_of(sim.state).exchange)
        for foe in fight_of(sim.state).reachable:
            if not guarding(sim.rules.data, foe):
                lose(sim, foe, row.params["hits"], row.name)
        return ["The character is lightning, and no attack reaches them."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if fight_of(state).own.get(RIDDEN) == fight_of(state).exchange else percent

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return f"In a flash of lightning the character is at a place they can see: {target}."


class WanderingLightning(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, BALLS, row.params["balls"])
        return [f"{row.params['balls']} balls of lightning float in the fight."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        fight = fight_of(sim.state)
        balls = left = fight.own.get(BALLS, 0)
        for _ in range(balls):
            foes = fight.reachable
            if not foes:
                break
            lose(sim, foes[sim.rng.roll("world", len(foes)) - 1], row.params["hits"], "a ball of lightning")
            left -= sim.rng.roll("world", row.params["gone"]) == 1
        note(sim, BALLS, left or None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = fight_of(state).own.get(BALLS, 0)
        return [f"{row.name}: {left} ball{'s' if left > 1 else ''}"] if left else []


class TakeTheAir(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, AIRLESS, fight_of(sim.state).exchange, blow.foe)
        return [f"{blow.foe.name} can't breathe."]

    def _step(self, state: GameState, foe: Foe) -> int:
        """Which turn without air this is, from 1; 0 for a foe that breathes."""
        since = foe.own.get(AIRLESS)
        return fight_of(state).exchange - since + 1 if since is not None else 0

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Its breath comes back if its attack does damage on a turn the character did not guard."""
        for foe in turn.hitters if turn.damage and not turn.guarded else ():
            if self._step(sim.state, foe) > 1:
                note(sim, AIRLESS, None, foe, f"{foe.name} can breathe again")

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        later, turns = [], row.params["exchanges"]
        for foe in fight_of(sim.state).standing:
            step = self._step(sim.state, foe)
            if step in (1, 2):
                name = WINDED if step == 1 else PRONE
                later.append(Later(foe, name, turns, f"{row.name}: {name} ({turns})"))
            elif step:
                note(sim, AIRLESS, None, foe)
                lose(sim, foe, row.params["hits"], "having no air")
        return later

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        step = self._step(state, foe)
        return {"can't breathe": 4 - step} if step else {}


class TurnToStone(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, STONE, fight_of(sim.state).exchange, blow.foe)
        return [f"{blow.foe.name}'s feet turn to stone: it can't run away."]

    def _step(self, state: GameState, foe: Foe) -> int:
        since = foe.own.get(STONE)
        return fight_of(state).exchange - since + 1 if since is not None else 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent // 2 if self._step(state, foe) > 2 else percent

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        later = []
        here = rifts.current(sim.state, sim.rules.data)
        guardian = here is not None and here[1].n == here[0].floors[-1].n
        for foe in fight_of(sim.state).standing:
            step = self._step(sim.state, foe)
            if step == 3 and foe.threat != "elite" and not guardian:
                note(sim, STONE, None, foe, f"{foe.name} is a statue; Life magic can turn it back")
                settle.give_in(sim, foe)
            elif step:
                later.append(Later(foe, SUNDERED, 1, f"{row.name}: {SUNDERED} (1)"))
        return later

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        step = self._step(state, foe)
        now = "half stone, attacks do half damage" if step > 2 else "turning to stone, can't run"
        return {now: min(step, 3)} if step else {}


class ArmTheRoom(Joined):
    def _raise(self, sim: Simulation) -> list[str]:
        """The weapon of each foe that has none in hand gets up, once."""
        fight = fight_of(sim.state)
        bare = [f for f in fight.foes if (not f.hits_left or f.own.get(LOST)) and not f.own.get(WEAPON)]
        for foe in bare:
            note(sim, WEAPON, UP, foe, f"{foe.name}'s weapon gets up and fights for the character")
        return [f"{f.name}'s weapon gets up and fights for the character." for f in bare]

    def _up(self, state: GameState) -> list[Foe]:
        return [f for f in fight_of(state).foes if f.own.get(WEAPON)]

    def _watch(self, sim: Simulation) -> None:
        for foe in fight_of(sim.state).foes:
            if foe.conditions.get(DISARMED, 0) > 0:
                note(sim, LOST, 1, foe)

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, ARMED, 1)
        self._watch(sim)
        return self._raise(sim) or ["Every weapon that is dropped from now on fights for the character."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        self._watch(sim)
        if act.target is not None:
            note(sim, AIMED, act.target)
        return []

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        up = [f for f in self._up(sim.state) if f.own.get(WEAPON) == UP]
        if not up:
            return None
        note(sim, WEAPON, DENTED, up[0])
        return f"{up[0].name}'s weapon takes {foe.name}'s attack."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        fight = fight_of(sim.state)
        self._watch(sim)
        if self._up(sim.state) and fight.reachable:
            aimed = next((f for f in fight.reachable if f.id == fight.own_words.get(AIMED)), None)
            lose(sim, aimed or fight.reachable[0], row.params["hits"], "the weapons")
        if fight.own.get(ARMED):
            self._raise(sim)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        up = len(self._up(state))
        return (
            [f"{row.name}: {up} weapon{'' if up == 1 else 's'} up"] if fight_of(state).own.get(ARMED) else []
        )


class WallOfBlades(_Lasting):
    key = BLADES
    says = "Blades turn in the air between the character and the foes."

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind != "attack" or not self.left(sim.state):
            return []
        cost = burn(sim, row.params["pays"], row.name)
        return [f"The character attacks through the blades and loses {cost} HP."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """On a turn the character guards they are held in, but for the one they are raised in."""
        first = self.left(sim.state) == row.params["turns"]
        for foe in turn.hitters if self.left(sim.state) and (first or not turn.guarded) else ():
            lose(sim, foe, row.params["hits"], "the blades")


class WakeTheTrees(_Lasting):
    key = TREES
    says = "The trees wake and take the character's side."

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "no trees grow in a rift" if state.rift is not None else None

    def _list(self, state: GameState) -> tuple[str, ...]:
        fight = fight_of(state)
        done = fight.own_words.get(DONE, "")
        every = (GUARD, *(f"{does} {f.id}" for does in (HIT, HOLD) for f in fight.reachable))
        return tuple(o for o in every if o.partition(" ")[0] != done)

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return self._list(state)

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return self._list(state) if self.left(state) else ()

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        fight = fight_of(sim.state)
        if not self.left(sim.state):
            return []
        if act.choice is not None and act.choice.partition(" ")[0] in (GUARD, HIT, HOLD):  # Not a season.
            note(sim, TOLD, act.choice)
        if not act.last:
            return []
        done = fight.own_words.get(DONE)
        what, _, at = fight.own_words.get(TOLD, "" if done == GUARD else GUARD).partition(" ")
        note(sim, TOLD, None)
        note(sim, DONE, what or None)
        foe = next((f for f in fight.reachable if f.id == at), None)
        if what == HIT and (foe := foe or next(iter(fight.reachable), None)) is not None:
            lose(sim, foe, row.params["hits"], "the trees")
            return [f"The trees strike {foe.name}: {_hits_left(foe)}."]
        if what == HOLD and foe is not None:
            note(sim, HELD_BACK, fight.exchange, foe)
            return [f"The trees hold {foe.name}: it can't attack this turn."]
        if what == GUARD:
            note(sim, COVER, fight.exchange)
        return []

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(HELD_BACK) == fight_of(state).exchange else percent

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        if fight_of(sim.state).own.get(COVER) != fight_of(sim.state).exchange:
            return None
        note(sim, COVER, None)
        return f"A tree takes {foe.name}'s attack."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self.left(state)
        if not left:
            return []
        return [
            f"{row.name}: {_turns(left)}; choose what they do with any move ({', '.join(self._list(state))})"
        ]


def _hits_left(foe: Foe) -> str:
    return f"{foe.hits_left} hit{'' if foe.hits_left == 1 else 's'} left" if foe.hits_left else "it is down"


class CageOfThorns(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        note(sim, CAGE, fight_of(sim.state).exchange + row.params["turns"] - 1, blow.foe)
        return [f"A cage of thorns closes round {blow.foe.name}."]

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        """Whether a caged foe that means to attack waits instead, before the player chooses a move."""
        fight, data = fight_of(sim.state), sim.rules.data
        for foe in fight.standing:
            if not _left(foe.own.get(CAGE), sim.state) or not _hits_hard(sim.state, data, foe):
                continue
            if sim.rng.roll("world", row.params["waits"]) == 1:
                note(sim, WAITS, fight.exchange, foe, f"{foe.name} waits in the cage this turn")

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.own.get(WAITS) == fight_of(state).exchange else percent

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in turn.hitters:
            if _left(foe.own.get(CAGE), sim.state):
                lose(sim, foe, row.params["hits"], "the thorns")

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = _left(foe.own.get(CAGE), state)
        waits = foe.own.get(WAITS) == fight_of(state).exchange
        return {f"in a cage of thorns{', waits this turn' if waits else ''}": left} if left else {}


class Trample(Joined):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        words, turns = [], row.params["exchanges"]
        for foe in fight_of(sim.state).reachable:
            shut = guarding(sim.rules.data, foe)
            if not shut:
                lose(sim, foe, row.params["hits"], row.name)
            if foe.hits_left:
                name = SUNDERED if shut else PRONE
                words.append(put(sim, foe, name, turns, f"{row.name}: {name} ({turns})"))
        return words


class TakeItsShape(Joined):
    def _beaten(self, state: GameState) -> tuple[str, ...]:
        return tuple(k for k, c in state.creatures.items() if c.down or c.settled)

    def _kept(self, state: GameState, row: OwnThing) -> str | None:
        held = state.skill_notes.get(row.id, {})
        known = held.get(SHAPE) if state.minutes < int(held.get("until", 0)) else None
        return str(known) if known in state.creatures else None

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return (
            None if self._beaten(state) else "you have beaten no creature yet, so there is no shape to take"
        )

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return self._beaten(state)

    def started(self, sim: Simulation, row: OwnThing) -> None:
        """A shape taken before the fight is still on."""
        if (shape := self._kept(sim.state, row)) is not None:
            note(sim, SHAPE, shape)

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
        if skill.id != row.id or choice is None:
            return []
        note(sim, SHAPE, choice)
        return [f"The character is now {sim.state.creatures[choice].name} to look at, and fights as one."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        foe = next((f for f in fight_of(sim.state).foes if f.id == act.target), None)
        kin = foe is not None and act.kind == "attack" and self._kin(sim.state, foe)
        if not kin:
            return []
        note(sim, CROSSED, 1)
        return ["The rest of its kind see through the shape."]

    def _kin(self, state: GameState, foe: Foe) -> bool:
        fight = fight_of(state)
        return (
            foe.creature is not None
            and foe.creature == fight.own_words.get(SHAPE)
            and not fight.own.get(CROSSED)
        )

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        shape = fight_of(state).own_words.get(SHAPE)
        if shape is None:
            return percent
        if self._kin(state, foe):
            return 0
        mine = None
        if data.elements is not None:
            mine = data.elements.affinities.get(state.creatures[shape].affinity or "")
        if mine is None:
            return percent
        if foe.affinity in mine.resists:
            return percent * (100 - row.params["resists"]) // 100
        return percent * (100 + row.params["weak"]) // 100 if foe.affinity in mine.weak_to else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        shape = fight_of(state).own_words.get(SHAPE)
        return [f"{row.name}: {state.creatures[shape].name}"] if shape is not None else []

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        known = self._beaten(state)
        if not known:
            return "you have beaten no creature yet, so there is no shape to take"
        return (
            None
            if bestiary.key_of(target) in known
            else f"target one of the creatures you have beaten: {list(known)}"
        )

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        shape, until = bestiary.key_of(target), sim.state.minutes + row.params["minutes"]
        name = sim.state.creatures[shape].name
        remember(sim, row, f"{row.name}: {name}, for an hour", shape=shape, until=until)
        return (
            f"For an hour the character has the shape of {name}, and its own kind takes them for one of them."
        )

    def lasts(self, state: GameState, row: OwnThing) -> str:
        shape = self._kept(state, row)
        if shape is None:
            return ""
        return f"You have the shape of {state.creatures[shape].name}; its own kind takes you for one of them."


RULES: dict[str, Joined] = {  # By skill id.
    "breathe_fire": BreatheFire(),
    "body_of_fire": BodyOfFire(),
    "whiteout": Whiteout(),
    "pull_them_under": PullThemUnder(),
    "ride_the_lightning": RideTheLightning(),
    "wandering_lightning": WanderingLightning(),
    "take_the_air": TakeTheAir(),
    "turn_to_stone": TurnToStone(),
    "arm_the_room": ArmTheRoom(),
    "wall_of_blades": WallOfBlades(),
    "wake_the_trees": WakeTheTrees(),
    "cage_of_thorns": CageOfThorns(),
    "trample": Trample(),
    "take_its_shape": TakeItsShape(),
}
