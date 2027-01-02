"""Conjuring (MF15.S7, D-247; docs/specs/affinity-conjuring-summoning.md). Its rows are in
`world/data/affinities/conjuring.yaml`.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own. What
stands beside the character is one list in the fight's words (`things`), each with the turn it was made in.
What lasts is kept as the last exchange it works in, the one now played too.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import NamedTuple

from pantheon.engine import evolutions, foe_hp, prices, skill_growth, techniques, weapon_magic
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import HIT_FORMS, Active, Spend
from pantheon.engine.magic import CLEAN
from pantheon.engine.own.joined import Mine
from pantheon.engine.own.parts import (
    Act,
    Blow,
    Found,
    Later,
    Path,
    Turn,
    can_stop,
    doing,
    fight_of,
    gain_stamina,
    lose,
    lose_hp,
    may_stop,
    met,
    note,
    put,
    running,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import named, naming
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

STANDS, RIGHT = "things_that_stand", "right_weapon"
HELD, PRONE, BURNING, HEAVY = "held", "prone", "burning", "heavy"
THINGS = "things"  # On the fight, in words: what stands, oldest first, as "sword:3 net:4".
SWORD, SHIELD, NET, BLAZE, LEFT = "sword", "shield", "net", "burning_sword", "weapon"
NAMES = {SWORD: "sword", SHIELD: "shield", NET: "net", BLAZE: "burning sword", LEFT: "weapon"}
BLADES = (SWORD, BLAZE, LEFT)  # What attacks.
SHIELDED, SCORCHED = "shielded", "scorched"  # On a foe: the turn a shield met it; the turn it was set alight.
STONE = "turn_to_statues"  # The last turn in which what stands is stone.
AXE, HAMMER, SPEAR = SHAPES = ("axe", "hammer", "spear")  # What Every Weapon uses at once.
MADE = (*SHAPES, SWORD, SHIELD)  # What Conjure Weapon makes (D-319): a thin sword and a round shield too.
STAFF = "staff"  # One more, with Walking Staff (D-268).
COPY = weapon_magic.COPY  # And one with Copy Weapon: what the foe uses (D-327, `own/evolutions.py`).
COPIED = "copied"  # On a foe: the turn in which a copy of its weapon met it.
SHAPE, PICKED = "shape", "shape_now"  # The shape used last, or two; the one picked for the attack now made.
OUT = "shape_out"  # The weapon made last, which a shield doesn't take the place of.
SWING = "shape_swing"  # What the next plain attack does too, with One More Swing (`skill_ways.py`).
SAME_AGAIN, ONE_MORE_SWING = "same_again", "one_more_swing"  # Two ways Conjure Weapon may grow (D-319).
WITH = "shape_with"  # The second one, made in the same move (D-319).
EVERY = "every"  # Picked: all three at once.
SPEARED = "speared"  # On a foe: the turn a spear kept it off.
FENCED = "fenced"  # On the fight: the turn in which the thin sword answers.
AXED = "axed"  # On the fight: the turn in which an axe left the character open.
ON_ME, ON = "on me", "on"  # What Lead Armour and Drop a Cage ask: the character, or a foe ("on f2").
WORN, LEADEN = "lead_armour", "leaden"  # On the character; on a foe.
SPIKES = "scatter_spikes"  # The last turn with spikes on the ground.
FRESH = "fresh_spikes"  # The turn they were laid in, until a foe comes at the character over them.
FELL = "fell_on_spikes"  # On a foe that fell at a turn's very end.
CAGE, CAGED = "drop_a_cage", "caged"  # On the character; on a foe.
WALL, KEPT_OFF = "wall_from_nothing", "behind_the_wall"  # The last turn it stands; on a foe it keeps off.
BUILT, WOUND = "standing_ballista", "ballista_wound"  # The turn it was made in; how often it was wound.
FIRE = "fire"  # The order.
CHAINED = "chained_to"  # On a foe: the turn the thing it is chained to was made in.
HEART = "spare_heart"
SAND_SHIELD, SAND_NET = "sand_shield", "sand_net"  # Copies that still wait (`joined_new.SandCopy`).
KINDS = {SWORD: BLADES, SHIELD: (SHIELD,), NET: (NET,)}  # What a skill that uses one thing up may name.


def _now(state: GameState) -> int:
    return fight_of(state).exchange


# Things That Stand ------------------------------------------------------------------------------------------


class Thing(NamedTuple):
    kind: str
    made: int  # The turn.


def things(state: GameState) -> list[Thing]:
    """What stands beside the character, oldest first."""
    kept = fight_of(state).own_words.get(THINGS, "").split()
    return [Thing(kind, int(made)) for kind, _, made in (k.partition(":") for k in kept)]


def _keep(sim: Simulation, standing: list[Thing]) -> None:
    note(sim, THINGS, " ".join(f"{t.kind}:{t.made}" for t in standing) or None)


def _stand(sim: Simulation, row: OwnThing, kind: str) -> list[str]:
    """One more thing stands; past the most there may be, the oldest ends."""
    up = [*things(sim.state), Thing(kind, _now(sim.state))]
    gone, up = up[: -row.params["most"]], up[-row.params["most"] :]
    _keep(sim, up)
    return [
        f"A {NAMES[kind]} stands beside the character.",
        *(f"The oldest thing, a {NAMES[t.kind]}, is gone." for t in gone),
    ]


def end_thing(sim: Simulation, thing: Thing) -> None:
    up = things(sim.state)
    up.remove(thing)
    _keep(sim, up)


def _oldest(state: GameState, kind: str) -> Thing | None:
    return next((t for t in things(state) if t.kind == kind), None)


def stands(state: GameState, kind: str) -> Thing | None:
    """The oldest thing of one of the `KINDS`."""
    return next((t for t in things(state) if t.kind in KINDS[kind]), None)


def kinds_up(state: GameState) -> tuple[str, ...]:
    """Which of the `KINDS` stand; none outside a fight."""
    return tuple(k for k in KINDS if state.fight is not None and stands(state, k))


def blades(state: GameState) -> int:
    return sum(t.kind in BLADES for t in things(state))


def stone(state: GameState) -> int:
    """The turns for which what stands is still stone, this one too."""
    return turns_left(state, fight_of(state).own.get(STONE))


class ThingsThatStand(Path):
    """Up to three things, each with one job. A sword attacks now and then; the others wait for theirs."""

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
        made = doing(acts, "stand")
        return _stand(sim, row, str(made.params["thing"])) if made is not None else []

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        every, n = doing(acts, "all_blades"), blades(state)
        return [Spend(every.effect.name, "", 0, n)] if every is not None and n else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """The net falls on a foe about to attack heavily, unless the character has just stopped it. A copy
        of sand falls first, and the net itself may then fall on another one."""
        net, sand = _oldest(sim.state, NET), fight_of(sim.state).own.get(SAND_NET, 0)
        ready: list[Thing | None] = [None] if sand else []
        ready += [net] if net is not None and not stone(sim.state) else []
        if not act.last:
            return []
        stopped, words = act.target if act.kind == "attack" and act.outcome in CLEAN else None, []
        for foe in fight_of(sim.state).reachable:
            if not ready:
                break
            if foe.intent != HEAVY or foe.id == stopped or not can_stop(sim, foe):
                continue
            if (falls := ready.pop(0)) is None:
                note(sim, SAND_NET, sand - 1 or None)
            else:
                end_thing(sim, falls)
            words.append(f"The net{' of sand' if falls is None else ''} falls on {foe.name}.")
            words.append(put(sim, foe, HELD, 1, f"Net: {HELD} (1)"))
        return words

    def takes_blow(self, sim: Simulation, row: OwnThing, foe: Foe) -> str | None:
        up = things(sim.state)
        if stone(sim.state) and up:
            end_thing(sim, up[0])
            return f"A {NAMES[up[0].kind]} of stone takes {foe.name}'s attack and breaks."
        shield, sand = _oldest(sim.state, SHIELD), fight_of(sim.state).own.get(SAND_SHIELD, 0)
        if sand:
            note(sim, SAND_SHIELD, sand - 1 or None)
        elif shield is not None:
            end_thing(sim, shield)
        if sand or shield is not None:  # It takes a part only, so the blow still comes.
            note(sim, SHIELDED, _now(sim.state), foe)
        return None

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        met_it = foe.own.get(SHIELDED) == _now(state)
        return percent * (100 - row.params["shield"]) // 100 if met_it else percent

    def _due(self, state: GameState, row: OwnThing, thing: Thing) -> int:
        """In how many turns it attacks: 0 for now."""
        every = row.params["slow" if thing.kind == BLAZE else "every"]
        age = _now(state) - thing.made
        return -age % every if age else every

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if stone(sim.state):
            return
        for thing in things(sim.state):
            up = fight_of(sim.state).reachable
            if thing.kind in BLADES and up and not self._due(sim.state, row, thing):
                lose(sim, up[0], row.params["hits"], NAMES[thing.kind].capitalize())
                if thing.kind == BLAZE and up[0].hp:
                    note(sim, SCORCHED, _now(sim.state), up[0])

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        lit = [f for f in fight_of(sim.state).standing if f.own.get(SCORCHED) == _now(sim.state)]
        turns = row.params["burns"]
        return [Later(f, BURNING, turns, f"Burning sword: {BURNING} ({turns})") for f in lit]

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return bool(things(state))

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        up = things(state)
        if not up:
            return []
        if left := stone(state):
            said = [NAMES[t.kind] for t in up]
            return [f"Turned to stone for {turns_word(left)}: {', '.join(said)}"]
        return [f"Standing beside you: {', '.join(self._told(state, row, t) for t in up)}"]

    def _told(self, state: GameState, row: OwnThing, thing: Thing) -> str:
        if thing.kind not in BLADES:
            return NAMES[thing.kind]
        due = self._due(state, row, thing)
        when = f"in {turns_word(due)}" if due else "at the end of this turn"
        return f"{NAMES[thing.kind]} (attacks {when})"


# The Right Weapon -------------------------------------------------------------------------------------------


def weapon_shapes(state: GameState, data: GameData, skill: Skill) -> tuple[str, ...]:
    """What Conjure Weapon can make, in a fight and outside one."""
    found = (*MADE, STAFF) if techniques.ready(state, data, skill.id) else MADE
    return (*found, COPY) if evolutions.has(state, evolutions.COPY) else found


def free_shapes(state: GameState, data: GameData, skill: Skill) -> tuple[str, ...]:
    """The shapes it can make now: in a fight none that it made last, unless it has grown Same Again."""
    again = state.fight is None or skill_growth.has(state, skill, SAME_AGAIN)
    last = [] if again else fight_of(state).own_words.get(SHAPE, "").split()
    return tuple(s for s in weapon_shapes(state, data, skill) if s not in last)


def uses(state: GameState, skill: Skill | None, shape: str) -> bool:
    """Whether the attack now made is made with this shape."""
    if skill is None:  # A plain attack with what was made has it once more, with One More Swing.
        return bool(state.conjured) and fight_of(state).own_words.get(SWING) == shape
    picked = fight_of(state).own_words.get(PICKED) if skill.id == "conjure_weapon" else None
    return picked == shape


class RightWeapon(Path):
    """A weapon made for each attack, and never the same one twice in a row."""

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        if skill.id != "conjure_weapon":
            return ()
        return free_shapes(state, data, skill)

    def picked(self, sim: Simulation, row: OwnThing, choice: str) -> None:
        note(sim, PICKED, choice)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        less = row.params["spear"]
        words = {
            AXE: "You use an axe: it does more damage, but attacks on you do "
            f"{row.params['open']} % more damage this turn.",
            HAMMER: "You use a hammer: blocking doesn't protect the foe.",
            SPEAR: f"You use a spear: if the foe still attacks you this turn, it does {less} % less damage.",
            SWORD: "You use a thin sword: if a foe attacks you this turn, you hit back, and the first one "
            f"that does loses {self._answer(state, data, row)} HP.",
        }
        made = weapon_magic.of(data, "conjure_weapon")
        if choice == SHIELD and made is not None and made.weapon is not None:
            words[SHIELD] = (
                "You attack from behind a round shield, and keep it in your other hand: attacks on you do "
                f"{made.weapon.cover} % less damage."
            )
        if choice == STAFF and (staff := techniques.of(data, "conjure_weapon")):
            back = prices.now(state, staff.params["stamina"])
            words[STAFF] = f"You use a staff: you get up to {back} stamina back, even if you miss."
        if choice == COPY and (copy := evolutions.row_of(data, evolutions.COPY)) is not None:
            more, less = copy.params["more"], copy.params["less"]
            words[COPY] = (
                "You use a copy of what the foe uses: it goes through a block, and any attack of that foe "
                f"does {less} % less damage this turn. Against a heavy attack it does {more} % more damage."
            )
        return [words[choice]] if choice in words else []

    def _uses(self, state: GameState, skill: Skill | None, shape: str) -> bool:
        return (skill is not None and skill.id == "every_weapon") or uses(state, skill, shape)

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._uses(state, skill, HAMMER) or (foe.intent == "guard" and uses(state, skill, COPY))

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend("Axe", "", 0, row.params["axe"])] if self._uses(state, skill, AXE) else []

    def _leaves(self, sim: Simulation, shape: str, foe: Foe | None) -> list[str]:
        """What this shape does hit or miss."""
        now = _now(sim.state)
        if shape == SPEAR and foe is not None:
            note(sim, SPEARED, now, foe)
        if shape == COPY and foe is not None:
            note(sim, COPIED, now, foe)
        if shape in (AXE, SWORD):
            note(sim, AXED if shape == AXE else FENCED, now)
        if shape == STAFF and (staff := techniques.of(sim.rules.data, "conjure_weapon")):
            return [gain_stamina(sim, prices.now(sim.state, staff.params["stamina"]), staff.name)]
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Hit or miss: the spear keeps its foe off, and the weapon in hand changes."""
        state = sim.state
        foe = next((f for f in fight_of(state).standing if f.id == act.target), None)
        said = fight_of(state).own_words
        swung = said.get(SWING)
        if swung and act.move == "attack":  # Any attack uses it up, or makes another weapon.
            note(sim, SWING, None)
            if act.skill is None and state.conjured:
                return self._leaves(sim, swung, foe)
        if (new := said.get(PICKED)) is None:
            if foe is not None and self._uses(state, act.skill, SPEAR):  # Every Weapon.
                note(sim, SPEARED, _now(state), foe)
            return []
        old, both = said.get(OUT) or said.get(SHAPE), [new, *said.get(WITH, "").split()]
        words = self._leaves(sim, new, foe)
        note(sim, PICKED, None)
        note(sim, WITH, None)
        note(sim, SHAPE, " ".join(both))
        if new == SHIELD:
            new = next((s for s in both if s != SHIELD), "")  # It changes no weapon.
        if not new:
            return words
        note(sim, OUT, new)
        if skill_growth.has(state, act.skill, ONE_MORE_SWING):
            note(sim, SWING, new)
        if old not in (None, SHIELD) and met(state, sim.rules.data, row.affinity):
            stands = running(state, sim.rules.data)[STANDS]
            if len(things(state)) < stands.params["most"]:  # It never takes the place of another thing.
                _stand(sim, stands, LEFT)
                words.append(f"The {old} stands beside the character.")
        return words

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        if fight_of(state).own.get(AXED) == _now(state):
            percent = percent * (100 + row.params["open"]) // 100
        kept_off = foe.own.get(SPEARED) == _now(state)
        return percent * (100 - row.params["spear"]) // 100 if kept_off else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        last = fight_of(state).own_words.get(SHAPE, "").split()
        return (
            [f"{row.name}: you used the {' and the '.join(map(weapon_magic.called, last))} last"]
            if last
            else []
        )

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """The thin sword answers the first foe that attacked."""
        near = [f for f in turn.hitters if f.hp]
        if near and fight_of(sim.state).own.get(FENCED) == _now(sim.state):
            lose_hp(sim, near[0], self._answer(sim.state, sim.rules.data, row), weapon_magic.name(SWORD))

    def _answer(self, state: GameState, data: GameData, row: OwnThing) -> int:
        """The HP it takes: a part of a plain hit with a weapon of this skill in hand."""
        armed = state.model_copy(update={"conjured": SWORD, "conjured_by": "conjure_weapon"})
        return skill_growth.part(foe_hp.hit(armed, data), row.params["sword"])


@contextmanager
def second_weapon(sim: Simulation, skill: Skill, shape: str, foe: Foe | None) -> Iterator[list[str]]:
    """The second weapon of one move is made, and what is done in here is done with it (D-319). Gives the
    words for what it does hit or miss."""
    rule, first = RULES[RIGHT], fight_of(sim.state).own_words.get(PICKED)
    assert isinstance(rule, RightWeapon)
    weapon_magic.make(sim, skill, shape, first)
    note(sim, PICKED, shape)
    yield rule._leaves(sim, shape, foe)
    if sim.state.fight is not None:
        note(sim, PICKED, first)
        note(sim, WITH, shape)


# Skills with a rule of their own ----------------------------------------------------------------------------


class FallingAnvil(Mine):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        raised = self.is_mine(skill, row) and foe.intent == HEAVY
        return [Spend(row.name, "", 0, row.params["hits"])] if raised else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        turns = row.params["exchanges"]
        if not blow.hits:
            return []
        if not blow.felled:
            return [put(sim, blow.foe, PRONE, turns, f"{row.name}: {PRONE} ({turns})")]
        after = techniques.ready(sim.state, sim.rules.data, row.id)
        near = fight_of(sim.state).others(blow.foe.id)
        if after is None or blow.foe.intent != HEAVY or not near:
            return []
        return [put(sim, near[0], PRONE, turns, f"{after.name}: {PRONE} ({turns})")]


class LeadArmour(Mine):
    """On the character it is armour; on a foe it is only a weight."""

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (ON_ME, *naming(ON, fight_of(state).reachable))

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        long = f"for {turns_word(row.params['turns'])}, this one included"
        if choice == ON_ME:
            return [f"You wear the armour {long}."]
        less = row.params["less"]
        return [
            f"{f.name} can't block {long}, and its heavy attacks do {less} % less damage to you."
            for f in named(state, choice, ON)
        ]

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
        last, on = _now(sim.state) + row.params["turns"] - 1, named(sim.state, choice, ON)
        for foe in on:
            note(sim, LEADEN, last, foe)
        if on:
            return [f"A suit of lead closes around {on[0].name}."]
        note(sim, WORN, last)
        return ["A suit of lead closes around the character."]

    def _heavy(self, state: GameState, foe: Foe) -> int:
        return turns_left(state, foe.own.get(LEADEN))

    def defence_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["defence"] if turns_left(state, fight_of(state).own.get(WORN)) else 0

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._heavy(state, foe) > 0

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return (
            percent * (100 - row.params["less"]) // 100
            if foe.intent == HEAVY and self._heavy(state, foe)
            else percent
        )

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = turns_left(state, fight_of(state).own.get(WORN))
        return [f"{row.name}: {turns_word(left)}"] if left else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._heavy(state, foe)
        return {"in lead armour": left} if left else {}


class ScatterSpikes(Mine):
    """Whoever falls on them is hurt, and the first to come at the character once they are there."""

    def _left(self, state: GameState) -> int:
        return turns_left(state, fight_of(state).own.get(SPIKES))

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, FRESH, _now(sim.state))
        note(sim, SPIKES, _now(sim.state) + row.params["turns"])
        return ["Spikes cover the ground."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        near = [f for f in turn.hitters if f.hp]
        if near and fight_of(sim.state).own.get(FRESH, _now(sim.state)) < _now(sim.state):
            note(sim, FRESH, None)
            if self._left(sim.state):
                lose(sim, near[0], row.params["hits"], row.name)

    def _fallen(self, sim: Simulation) -> set[str]:
        """Who was knocked down since the last turn closed, by id."""
        ends = [i for i, (type_, _) in enumerate(sim.events) if type_ == "exchange_ended"]
        since = sim.events[ends[-1] + 1 if ends else 0 :]
        return {str(p["foe"]) for t, p in since if t == "condition_applied" and p["condition"] == PRONE}

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        down = self._fallen(sim)
        for foe in fight_of(sim.state).standing:
            fell = foe.id in down or foe.own.get(FELL)
            note(sim, FELL, None, foe)
            if fell and self._left(sim.state):
                lose(sim, foe, row.params["hits"], row.name)
        return []

    def drawn(self, sim: Simulation, row: OwnThing) -> None:
        down = self._fallen(sim) if self._left(sim.state) else set()
        for foe in fight_of(sim.state).standing:
            if foe.id in down:
                note(sim, FELL, 1, foe)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._left(state)
        return [f"{row.name}: spikes on the ground for {turns_word(left)}"] if left else []


class DropACage(Mine):
    """Around a foe it breaks once the character attacks it. Around the character nothing gets in or out."""

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        free = [f for f in fight_of(state).reachable if may_stop(state, data, f)]
        return (ON_ME, *naming(ON, free))

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        long = f"for {turns_word(row.params['turns'])}, this one included"
        if choice == ON_ME:
            return [f"No attack reaches you {long}, and you can't attack in that time."]
        return [f"{f.name} can't attack you {long}, unless you attack it." for f in named(state, choice, ON)]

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
        last, on = _now(sim.state) + row.params["turns"] - 1, named(sim.state, choice, ON)
        for foe in on:
            note(sim, CAGED, last, foe)
            note(sim, "stopped", last, foe)
        if on:
            return [f"A cage drops over {on[0].name}."]
        note(sim, CAGE, last)
        return ["A cage drops over the character."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """Any attack on the foe in it breaks it, whatever was used, hit or miss."""
        foe = next((f for f in fight_of(sim.state).standing if f.id == act.target), None)
        if act.kind != "attack" or foe is None or not self._in(sim.state, foe):
            return []
        note(sim, CAGED, None, foe)
        return [f"The cage around {foe.name} breaks."]

    def _in(self, state: GameState, foe: Foe) -> int:
        return turns_left(state, foe.own.get(CAGED))

    def _mine(self, state: GameState) -> int:
        return turns_left(state, fight_of(state).own.get(CAGE))

    def bars(self, state: GameState, row: OwnThing, move: str) -> str | None:
        inside = move == "attack" and self._mine(state)
        return "you are inside your cage, so you can't attack" if inside else None

    def bars_skill(self, state: GameState, row: OwnThing, skill: Skill) -> str | None:
        if state.fight is None or skill.form not in HIT_FORMS:
            return None
        return self.bars(state, row, "attack")

    def slips(self, state: GameState, row: OwnThing) -> str | None:
        return row.name if self._mine(state) else None

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if self._in(state, foe) else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = self._mine(state)
        return [f"{row.name}: you are inside it for {turns_word(left)}"] if left else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = self._in(state, foe)
        return {"in a cage": left} if left else {}


class WallFromNothing(Mine):
    """One foe on this side, all the others on the far one."""

    def aims(self, skill: Skill) -> bool:
        return True

    def _left(self, state: GameState) -> int:
        return turns_left(state, fight_of(state).own.get(WALL))

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        last = _now(sim.state) + row.params["turns"] - 1
        note(sim, WALL, last)
        off = [f for f in fight_of(sim.state).standing if f.id != target]
        for foe in off:
            note(sim, KEPT_OFF, last, foe)
            note(sim, "stopped", last, foe)
        names = " and ".join(f.name for f in off)
        return [f"A wall stands between the character and {names}." if off else "A wall stands there."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if turns_left(state, foe.own.get(KEPT_OFF)) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = turns_left(state, foe.own.get(KEPT_OFF))
        return {"behind your wall": left} if left else {}


class RainOfSwords(Mine):
    """Every foe, then all that stands falls on the one that was aimed at."""

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        n = len(things(state)) if self.is_mine(skill, row) else 0
        return [Spend(row.name, "", 0, n)] if n else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        for foe in list(fight_of(sim.state).reachable):
            if foe.id != blow.foe.id:
                lose(sim, foe, row.params["hits"], row.name)
        if not things(sim.state):
            return []
        _keep(sim, [])
        return ["All that stood beside the character breaks apart."]


class StandingBallista(Mine):
    """It waits for its order. Each later turn in which the character blocks all harm winds it once more."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, BUILT, _now(sim.state))
        note(sim, WOUND, None)
        return ["A giant crossbow stands beside the character."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        own, now = fight_of(sim.state).own, _now(sim.state)
        if turn.guarded and not turn.damage and own.get(BUILT, now) < now:
            note(sim, WOUND, min(row.params["most"], own.get(WOUND, 0) + 1))

    def _hits(self, state: GameState, row: OwnThing) -> int:
        """What it would do now."""
        return fight_of(state).own.get(WOUND, 0)

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return naming(FIRE, fight_of(state).reachable) if self._hits(state, row) else ()

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"First you fire the ballista at {f.name}." for f in named(state, choice, FIRE)]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        words, hits = [], self._hits(sim.state, row)
        for foe in named(sim.state, choice, FIRE):
            note(sim, BUILT, None)
            note(sim, WOUND, None)
            lose(sim, foe, hits, row.name)
            words.append(f"The ballista fires at {foe.name}{'' if foe.hp else ', who falls'}.")
        return words

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if (hits := self._hits(state, row)) == 0:
            return []
        return [f"{row.name}: fire it with any move, {hits} hit{'' if hits == 1 else 's'} now"]


# Joined skills ----------------------------------------------------------------------------------------------


class SuddenChains(Mine):
    """It leans on Things That Stand: the foe is tied to one of them for as long as that stands, and to a
    weapon if there is one, as nothing uses a weapon up."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        up = things(sim.state)
        if not blow.hits or not blow.foe.hp or not up:
            return []
        post = next((t for t in reversed(up) if t.kind in BLADES), up[-1])
        note(sim, CHAINED, post.made, blow.foe)
        return [f"{blow.foe.name} is chained to the {NAMES[post.kind]}."]

    def _tied(self, state: GameState, foe: Foe) -> bool:
        made = foe.own.get(CHAINED)
        return made is not None and any(t.made == made for t in things(state))

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return 0 if foe.intent == HEAVY and self._tied(state, foe) else percent

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"chained": 1} if self._tied(state, foe) else {}


class SpareHeart(Mine):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, HEART, 1)
        return ["A second heart beats beside the first."]

    def saves(self, sim: Simulation, row: OwnThing) -> int | None:
        if not fight_of(sim.state).own.get(HEART):
            return None
        note(sim, HEART, None)
        return 1

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: you have a second heart"] if fight_of(state).own.get(HEART) else []


class TurnToStatues(Mine):
    """It leans on Things That Stand, whose rule reads the span (`stone`)."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if STANDS not in running(sim.state, sim.rules.data) or not things(sim.state):
            return []
        note(sim, STONE, _now(sim.state) + row.params["turns"] - 1)
        return ["What stands beside the character turns to stone."]


RULES: dict[str, Path] = {STANDS: ThingsThatStand(), RIGHT: RightWeapon()}
SKILLS: dict[str, Path] = {
    "falling_anvil": FallingAnvil(),
    WORN: LeadArmour(),
    SPIKES: ScatterSpikes(),
    CAGE: DropACage(),
    WALL: WallFromNothing(),
    "rain_of_swords": RainOfSwords(),
    BUILT: StandingBallista(),
    "sudden_chains": SuddenChains(),
    HEART: SpareHeart(),
    STONE: TurnToStatues(),
}
