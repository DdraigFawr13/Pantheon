"""Summoning (MF15.S8, D-247; docs/specs/affinity-conjuring-summoning.md). Its rows are in
`world/data/affinities/summoning.yaml`.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own (D-251;
docs/specs/varied-skills/s5.md). A creature does not die: it goes home. One body at a time stands beside the
character, so a creature and a `Fight.body` send each other away. What is on its way counts down at each
turn's end but the one it was called in. What lasts is kept as the last exchange it works in.
"""

from __future__ import annotations

from pantheon.engine.checks import Outcome
from pantheon.engine.effects import CREATURE, Active, Spend, dismiss_body, helped_at
from pantheon.engine.own.joined import Mine
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Found,
    Later,
    Path,
    Turn,
    burn,
    chosen,
    doing,
    fight_of,
    heal,
    lose,
    mark,
    marked,
    may_stop,
    met,
    note,
    put,
    running,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import astray
from pantheon.engine.state import AWAY, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import Effect, GameData, OwnThing, Skill

SUMMONING, YOURS, ON_WAY = "summoning", "your_creature", "on_its_way"
PRONE, BURNING, DISARMED, SUNDERED, BLOCKS = "prone", "burning", "disarmed", "sundered", "guard"
ATTACK, PROTECT = "attack", "protect"  # What a creature is told, with any move.
USES, SINCE = "creature_uses", "creature_since"  # The times it still protects; the turn it last attacked.
TOLD = "creature_attacks"  # It is told to attack; else it protects.
TOOK = "creature_took"  # The turn it met an attack in, on the fight and on that attack's foe.
CONTRACT = "signed_contract"
COMING, DUE = "coming", "coming_due"  # The skill that called it, and the turns left.
CALLED, LANDED = (
    "coming_called",
    "coming_landed",
)  # The turn it was called in; the skill whose creature fells foes.
BATS = "bat_swarm"  # On a foe: the turn its attack does less in.
WORM, WORM_AT, CARRIED = "worm_under", "worm_at", "worm_carries"  # Whom it is under, and the turn it comes.
FOE, YOU = "under a foe", "under you"  # What Burrowing Worm asks.
WEAPON, ARMOUR = "weapon", "armour"  # What Rust Eater asks.
STOPS, ROAR = "open_call", "distant_roar"
GUARDIAN, MISSED, FALLS = "winged_guardian", "guardian_missed", "guardian_drops"
LIFT_YOU, LIFT_FOE = "lift you", "lift a foe"  # What Winged Guardian asks.
STILL = "creature_still"  # The last turn it stands still in time (`joined_new.TakeItsTurn`).
SPELL, HAS_SWORD, HAS_NET = "creature_spell", "creature_sword", "creature_net"  # What it was taught or given.
CAUGHT, CASTS = "creature_net_on", "creature_casts"  # On a foe: the turn it protects from it with a net; the
# turn it attacks it in with a spell.
TO_YOU, TO_IT = "heal yourself", "heal your creature"  # What Trade Wounds asks.


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _called(data: GameData, skill_id: str) -> Effect:
    """The effect of the skill that called a creature, which holds its numbers."""
    return next(e for e in data.effects if e.id == f"own_{skill_id}")


def _number(effect: Effect, key: str) -> int:
    return int(str(effect.params.get(key, 0)))


def _others(state: GameState, foe: Foe) -> list[Foe]:
    return [f for f in fight_of(state).reachable if f.id != foe.id]


def _no_target(state: GameState, target: str | None) -> str | None:
    """Why this names no foe within reach."""
    within = [f.id for f in fight_of(state).reachable]
    return None if target in within else f"this needs a target: one of {within}"


# Your Creature ----------------------------------------------------------------------------------------------


def creature(state: GameState) -> str | None:
    """The skill that called the creature beside the character, while it can still protect them."""
    fight = fight_of(state)
    return fight.own_words.get(CREATURE) if fight.own.get(USES) else None


def _name(state: GameState, data: GameData) -> str:
    """What stands there, also in the turn in which it leaves."""
    return str(_called(data, fight_of(state).own_words[CREATURE]).params["who"])


def still(state: GameState) -> int:
    """The turns for which it stands still in time, this one too."""
    return turns_left(state, fight_of(state).own.get(STILL))


def _forgets(sim: Simulation) -> None:
    """What was done to a creature goes with it."""
    for key in (STILL, SPELL, HAS_SWORD, HAS_NET):
        note(sim, key, None)


def _goes_home(sim: Simulation) -> None:
    for key in (CREATURE, USES, SINCE, TOLD):
        note(sim, key, None)
    _forgets(sim)


def _strikes(sim: Simulation, foe: Foe, hits: int) -> None:
    """It attacks, and its turns are counted anew."""
    fight = fight_of(sim.state)
    lose(sim, foe, hits + fight.own.get(HAS_SWORD, 0), f"your {_name(sim.state, sim.rules.data)}")
    note(sim, HAS_SWORD, None)
    note(sim, SINCE, _now(sim.state))
    if SPELL in fight.own_words and foe.hp:
        note(sim, CASTS, _now(sim.state), foe)


class YourCreature(Path):
    """One creature beside you, told to attack or to protect."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id != "send_it_forward":
            return None
        if creature(state) is None:
            return "you have no creature with you"
        return "your creature stands still in time" if still(state) else None

    def aims(self, skill: Skill) -> bool:
        return skill.id == "send_it_forward"

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (ATTACK, PROTECT) if creature(state) and not still(state) else ()

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice is not None:  # With none, the last one holds.
            note(sim, TOLD, 1 if choice == ATTACK else None)
        return []

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        as_one = doing(acts, "as_one")
        if as_one is None or not creature(state) or still(state) or not fight_of(state).own.get(TOLD):
            return []
        return [Spend(as_one.effect.name, "", 0, int(as_one.params["hits"]))]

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
        if (rush := doing(acts, "rush")) is not None:
            foe = next(f for f in fight_of(sim.state).reachable if f.id == target)
            _strikes(sim, foe, int(rush.params["hits"]))
            return []
        if (call := doing(acts, "creature")) is None:
            return []
        dismiss_body(sim)
        _forgets(sim)
        for key, to in ((CREATURE, skill.id), (USES, call.params["uses"]), (SINCE, _now(sim.state))):
            note(sim, key, to)
        note(sim, TOLD, None)
        return [f"A {call.params['who']} from somewhere else stands beside the character."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Whatever another skill raised beside the character sends it home."""
        if not creature(sim.state) or fight_of(sim.state).body is None:
            return []
        said = f"The {_name(sim.state, sim.rules.data)} goes home."
        _goes_home(sim)
        return [said]

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        state, own = sim.state, fight_of(sim.state).own
        if not creature(state) or own.get(TOLD) or marked(state, TOOK) or still(state):
            return None
        mark(sim, TOOK)
        note(sim, USES, own[USES] - 1)
        if own.get(HAS_NET):
            note(sim, CAUGHT, _now(state), foe)
        if met(state, sim.rules.data, row.affinity):
            _sooner(sim, row.params["sooner"])
        if turns_left(state, own.get(CONTRACT)):
            the = self._the(state, sim.rules.data)
            return f"{the} stops {foe.name}'s whole attack{self._gone(state)}."
        note(sim, TOOK, _now(state), foe)
        return None

    def _the(self, state: GameState, data: GameData) -> str:
        return f"The {_name(state, data)}"

    def _gone(self, state: GameState) -> str:
        return "" if creature(state) else ", and goes home"

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["cut"]) // 100 if foe.own.get(TOOK) == _now(state) else percent

    def soften(self, state: GameState, data: GameData, row: OwnThing, percent: int) -> tuple[int, str]:
        met_ = next((f for f in fight_of(state).foes if f.own.get(TOOK) == _now(state)), None)
        if met_ is None:
            return percent, ""
        said = f"{self._the(state, data)} takes a part of {met_.name}'s attack"
        return percent, f"{said}{self._gone(state)}."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        state, own = sim.state, fight_of(sim.state).own
        if not (skill := creature(state)):
            if fight_of(state).own_words.get(CREATURE):
                _goes_home(sim)
            return
        foe = helped_at(fight_of(state))
        if own.get(TOLD) and foe is not None and not self._wait(state, sim.rules.data):
            _strikes(sim, foe, _number(_called(sim.rules.data, skill), "hits"))

    def _wait(self, state: GameState, data: GameData) -> int:
        """The turns before the one it can attack in: 0 is this one."""
        fight = fight_of(state)
        every = _number(_called(data, fight.own_words[CREATURE]), "every")
        return max(0, fight.own[SINCE] + every - fight.exchange, still(state))

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not creature(state):
            return []
        if left := still(state):
            return [f"{_name(state, data).capitalize()}: stands still in time, {turns_word(left)}"]
        own, wait = fight_of(state).own, self._wait(state, data)
        does = "attacks" if own.get(TOLD) else "protects you"
        ready = f"its next attack can come in {turns_word(wait)}" if wait else "it can attack this turn"
        n = own[USES]
        times = f"can protect you {n} more time{'' if n == 1 else 's'}"
        return [f"{_name(state, data).capitalize()}: {does}, {times}, {ready}"]


# On Its Way -------------------------------------------------------------------------------------------------


def on_way(state: GameState) -> str | None:
    """The skill whose creature is on its way."""
    return fight_of(state).own_words.get(COMING)


def _sooner(sim: Simulation, turns: int) -> None:
    if on_way(sim.state):
        note(sim, DUE, max(0, fight_of(sim.state).own.get(DUE, 0) - turns))


class OnItsWay(Path):
    """One creature on its way, which hits hard once it comes."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if skill.id == "call_it_closer":
            return None if on_way(state) else "nothing is on its way"
        return "something is on its way already" if on_way(state) else None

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
        if (call := doing(acts, "calls")) is None:
            return []
        note(sim, COMING, skill.id)
        note(sim, DUE, call.params["turns"])
        mark(sim, CALLED)
        return [f"Somewhere far away, a {call.params['who']} hears the call."]

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if (call := doing(blow.acts, "closer")) is not None and blow.hits:
            _sooner(sim, int(call.params["turns"]))
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if (skill := on_way(sim.state)) is None:
            return
        if not marked(sim.state, CALLED):
            _sooner(sim, 1)
        if fight_of(sim.state).own.get(DUE):
            return
        fight, effect = fight_of(sim.state), _called(sim.rules.data, skill)
        note(sim, COMING, None)
        if (foe := helped_at(fight)) is None:
            return
        others = _others(sim.state, foe)
        lose(sim, foe, _number(effect, "hits"), effect.name)
        for other in others if _number(effect, "others") else ():
            lose(sim, other, _number(effect, "others"), effect.name)
        if _number(effect, "exchanges"):
            note(sim, LANDED, skill)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        if (skill := fight_of(sim.state).own_words.get(LANDED)) is None:
            return []
        note(sim, LANDED, None)
        effect = _called(sim.rules.data, skill)
        turns = _number(effect, "exchanges")
        up = fight_of(sim.state).reachable
        return [Later(f, PRONE, turns, f"{effect.name}: {PRONE} ({turns})") for f in up]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if (skill := on_way(state)) is None:
            return []
        due = max(1, fight_of(state).own.get(DUE, 0))
        when = "at the end of this turn" if due == 1 else f"in {turns_word(due)}, this one too"
        return [f"{_called(data, skill).name}: comes {when}"]


# Skills with a rule of their own ----------------------------------------------------------------------------


class BatSwarm(Mine):
    """A foe about to attack hits another one in the dark. If the hit was not clean, it still finds the
    character, but badly."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe = blow.foe
        other = next(iter(_others(sim.state, foe)), None)
        if not foe.hp or foe.intent == BLOCKS or other is None:
            return []
        lose(sim, other, row.params["hits"], f"{foe.name}'s own attack", foe.hit_hp)
        return [f"Bats cover {foe.name}'s eyes, and it attacks {other.name}."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if not self.is_mine(act.skill, row) or act.outcome is not Outcome.SUCCESS_AT_COST:
            return []
        foe = next(f for f in fight_of(sim.state).foes if f.id == act.target)
        note(sim, BATS, _now(sim.state), foe)
        return [f"Bats cover {foe.name}'s eyes."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        bats = foe.own.get(BATS) == _now(state)
        return percent * (100 - row.params["cut"]) // 100 if bats else percent


class BurrowingWorm(Mine):
    """It comes up in the next turn, once the character has moved and before a foe attacks."""

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return (FOE, YOU)

    def not_with(self, state: GameState, choice: str, target: str | None) -> str | None:
        return _no_target(state, target) if choice == FOE else None

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == YOU:
            return ["Next turn, the worm carries you out of reach, and no attack reaches you."]
        return ["Next turn, the worm comes up under the foe you choose, before it attacks."]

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
        if not self.is_mine(skill, row):
            return []
        words = self._comes_up(sim, row)  # The one of last turn, before this one is on its way.
        note(sim, WORM, target if choice == FOE else YOU)
        note(sim, WORM_AT, _now(sim.state) + 1)
        return [*words, "The ground swells where something digs."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        return self._comes_up(sim, row)

    def _comes_up(self, sim: Simulation, row: OwnThing) -> list[str]:
        fight = fight_of(sim.state)
        if fight.own.get(WORM_AT) != fight.exchange:
            return []
        under = fight.own_words.get(WORM)
        note(sim, WORM_AT, None)
        note(sim, WORM, None)
        if under == YOU:
            mark(sim, CARRIED)
            return ["The worm comes up and carries the character out of reach."]
        up = fight.reachable
        foe = next((f for f in up if f.id == under), next(iter(up), None))  # Its own foe may be down.
        if foe is None:
            return []
        turns = row.params["exchanges"]
        down = put(sim, foe, PRONE, turns, f"{row.name}: {PRONE} ({turns})")
        return [f"The worm comes up under {foe.name}.", down]

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, CARRIED) else None

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        fight = fight_of(state)
        under = fight.own_words.get(WORM)
        if under is None or not turns_left(state, fight.own.get(WORM_AT)):
            return []
        whom = "you" if under == YOU else next(f.name for f in fight.foes if f.id == under)
        return [f"{row.name}: comes up under {whom}"]


class RustEater(Mine):
    """Its weapon or its armour, as the player chooses once the hit is clean."""

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        return (WEAPON, ARMOUR) if foe.hits_left > 1 else ()

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.foe.hp:
            return []
        name = SUNDERED if chosen(sim.state, row.id) == ARMOUR else DISARMED
        turns = row.params["exchanges"]
        return [put(sim, blow.foe, name, turns, f"{row.name}: {name} ({turns})")]


class _Unrolled(Mine):
    """A ward that always works."""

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


class OpenCall(_Unrolled):
    """One of three comes: against every foe, between them and the character, or to heal."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        came = sim.rng.roll("world", 3)
        if came == 1:
            for foe in fight_of(sim.state).reachable:
                lose(sim, foe, row.params["hits"], row.name)
            return ["Something with too many arms comes, and strikes at every foe."]
        if came == 2:
            mark(sim, STOPS)
            return ["Something as wide as a wall comes, and stands before the character."]
        healed = heal(sim, row.params["heal"], row.name, skill=True)
        return [f"Something small and warm comes, and heals {healed} HP."]

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if marked(state, STOPS) else None


class DistantRoar(_Unrolled):
    """Nobody dares to attack; not next turn either, if something really comes."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, ROAR, _now(sim.state) + (row.params["more"] if on_way(sim.state) else 0))
        return ["Something far away roars."]

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if turns_left(state, fight_of(state).own.get(ROAR)) else None

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = turns_left(state, fight_of(state).own.get(ROAR))
        return [f"{row.name}: no foe attacks you, {turns_word(left)}"] if left else []


class TramplingHerd(Mine):
    """It hits every foe, and one that was knocked down harder."""

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        down = self.is_mine(skill, row) and foe.conditions.get(PRONE, 0) > 0
        return [Spend(row.name, "", 0, row.params["more"])] if down else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        turns, tag = row.params["exchanges"], f"{row.name}: {PRONE} ({row.params['exchanges']})"
        for foe in _others(sim.state, blow.foe):
            down = foe.conditions.get(PRONE, 0) > 0
            lose(sim, foe, row.params["hits"] + (row.params["more"] if down else 0), row.name)
        return [put(sim, f, PRONE, turns, tag) for f in fight_of(sim.state).reachable]


class WingedGuardian(Mine):
    """It keeps the first attack of each turn off the character, or drops a foe from high up."""

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return (LIFT_YOU, LIFT_FOE)

    def not_with(self, state: GameState, choice: str, target: str | None) -> str | None:
        return _no_target(state, target) if choice == LIFT_FOE else None

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        return None if may_stop(state, data, foe) else f"{foe.name} can't be stopped again so soon"

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == LIFT_YOU:
            return [f"For {turns_word(row.params['turns'])}, the first attack on you each turn misses."]
        return ["The foe is out of the fight this turn. Then it falls."]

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
        if not self.is_mine(skill, row):
            return []
        if choice == LIFT_YOU:
            note(sim, GUARDIAN, _now(sim.state) + row.params["turns"] - 1)
            return ["Great wings close around the character."]
        foe = next(f for f in fight_of(sim.state).reachable if f.id == target)
        put(sim, foe, AWAY, row.params["exchanges"], f"{row.name}: {AWAY} ({row.params['exchanges']})")
        note(sim, FALLS, _now(sim.state) + row.params["exchanges"] - 1, foe)
        return [f"Great wings carry {foe.name} up and away."]

    def strays(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        up = turns_left(sim.state, fight_of(sim.state).own.get(GUARDIAN))
        if not up or marked(sim.state, MISSED):
            return None
        mark(sim, MISSED)
        return astray(sim, foe, f"{foe.name} strikes where the character was before the wings lifted")

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        for foe in fight_of(sim.state).standing:
            if foe.own.get(FALLS) == _now(sim.state):
                lose(sim, foe, row.params["hits"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = turns_left(state, fight_of(state).own.get(GUARDIAN))
        return [f"{row.name}: the first attack each turn misses, {turns_word(left)}"] if left else []


# Joined skills ----------------------------------------------------------------------------------------------


class BurningCreature(Mine):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not creature(sim.state):
            return []
        turns = row.params["exchanges"]
        tag = f"{row.name}: {BURNING} ({turns})"
        return [put(sim, f, BURNING, turns, tag) for f in _others(sim.state, blow.foe)]


class TradeWounds(Mine):
    """A time that the creature protects, for HP; either way."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return None if creature(state) else "you have no creature with you"

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return (TO_YOU, TO_IT)

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        """It is healed only up to what it came with."""
        if (called := creature(state)) is None:
            return ()
        hurt = fight_of(state).own[USES] < _number(_called(data, called), "uses")
        return self.choices(skill) if hurt else (TO_YOU,)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice == TO_YOU:
            last = " It can't do that again, so it goes home." if fight_of(state).own.get(USES) == 1 else ""
            return [f"Your creature can protect you 1 time less, and you heal.{last}"]
        return ["You lose HP, and your creature can protect you 1 more time."]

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
        if not self.is_mine(skill, row):
            return []
        uses = fight_of(sim.state).own[USES]
        if choice == TO_IT:
            burn(sim, row.params["pays"], row.name, price=True)
            note(sim, USES, uses + 1)
            return ["The creature's wounds close, and the character bleeds."]
        healed = heal(sim, row.params["heal"], row.name, skill=True)
        home = "" if uses > 1 else f" The {_name(sim.state, sim.rules.data)} goes home."
        note(sim, USES, uses - 1)
        if home:
            _goes_home(sim)
        return [f"{row.name} heals {healed} HP.{home}"]


class SignedContract(Mine):
    """The creature stops whole attacks (`YourCreature.takes_blow`)."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, CONTRACT, _now(sim.state) + row.params["turns"] - 1)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = turns_left(state, fight_of(state).own.get(CONTRACT))
        return [f"{row.name}: your creature stops whole attacks, {turns_word(left)}"] if left else []


class ArriveNow(Mine):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        idle = ON_WAY in running(state, data) and not on_way(state)
        return "nothing is on its way" if idle else None

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if on_way(sim.state):
            note(sim, DUE, 0)
        return []


RULES: dict[str, Path] = {YOURS: YourCreature(), ON_WAY: OnItsWay()}
SKILLS: dict[str, Path] = {
    BATS: BatSwarm(),
    "burrowing_worm": BurrowingWorm(),
    "rust_eater": RustEater(),
    STOPS: OpenCall(),
    ROAR: DistantRoar(),
    "trampling_herd": TramplingHerd(),
    GUARDIAN: WingedGuardian(),
    "burning_creature": BurningCreature(),
    "trade_wounds": TradeWounds(),
    CONTRACT: SignedContract(),
    "arrive_now": ArriveNow(),
}
