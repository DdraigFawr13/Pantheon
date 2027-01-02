"""The joined skills between two of MF15's affinities (MF15.S10, D-247; docs/specs/joined-new.md). Their rows
are in `world/data/adapted/mf15_s10.yaml`.

`RULES` holds the rule of each, by skill id. One that leans on a path does nothing for it while that path is
not carried. What a creature was given or taught is kept with the creature's own numbers (`summoning.py`), and
goes home with it.
"""

from __future__ import annotations

from collections.abc import Iterator

from pantheon.engine import effects, foe_hp, own_paths, prices, techniques
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend, active, helped_at
from pantheon.engine.magic import HELD, hit_conditions, hit_length
from pantheon.engine.own import arcane, conjuring, illusion, poison, summoning
from pantheon.engine.own.joined import Joined, Mine
from pantheon.engine.own.parts import (
    SOURCE,
    Act,
    Blow,
    Found,
    Later,
    Turn,
    burn,
    can_stop,
    fight_of,
    gain_mana,
    lose,
    mark,
    marked,
    note,
    pay,
    put,
    running,
    turns_left,
    turns_word,
)
from pantheon.engine.own.shared import gives_in
from pantheon.engine.own.time import points_of
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, OwnThing, Skill

PRONE = "prone"
SWINGS, FORCE, AIMED = (
    "pendulum",
    "pendulum_hits",
    "pendulum_at",
)  # When it comes back, and how hard; at whom.
THROWN = "throw_what_stands"  # Which kind is being thrown.
LAST_SPELL = "last_common_spell"
BURIED, BURIED_AT, SPRUNG = "buried_spell", "buried_at", "sprung"  # Which, since when; on a foe, the turn.
ONE_DOSE, TWO_DOSES = "1 dose", "2 doses"
BELIEVES = "imaginary_poison"  # On a foe: the last turn in which the doses it believes in count.
LONG_AGO = "poisoned_long_ago"  # On a foe: it has been.
GLASS, TURNED = "hourglass", "hourglass_turned"  # The turn it was set up in; the last one with its bonus.
TURN_IT = "turn it over"
SAND_SWORD = "sand_sword"  # The turn at whose end it attacks.
NO_CREATURE = "you have no creature with you"
NOTHING_STANDS = "nothing stands beside you"


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _aimed(state: GameState, target: str | None) -> Foe | None:
    """The foe a block was aimed at, or else the first within reach."""
    fight = fight_of(state)
    return next((f for f in fight.reachable if f.id == target), None) or helped_at(fight)


def _common_spells(state: GameState, data: GameData) -> list[Skill]:
    """The Common attack spells the character can use, in the order learned."""
    found = [skill_data(state, data, i) for i in state.usable_skills]
    return [s for s in found if s is not None and _is_common_spell(s) and _open(state, data, s)]


def _is_common_spell(skill: Skill | None) -> bool:
    return skill is not None and skill.rarity == "common" and arcane.strikes(skill)


def _open(state: GameState, data: GameData, skill: Skill) -> bool:
    """Whether the path it belongs to, if any, is carried."""
    path = own_paths.path_of(data, skill)
    return path is None or path.id in running(state, data) or skill.id in path.older


def _leaves(sim: Simulation, spell: Skill, foe: Foe) -> Iterator[tuple[str, int, str]]:
    """What a spell leaves on a foe that it hits: each condition, its turns and the Ledger's words. Its own
    rule has no part in this."""
    state, data = sim.state, sim.rules.data
    found = [(c, hit_length(data, c)) for c in hit_conditions(state, data, spell)]
    seen = effects.facts(data, foe, fight_of(state))
    found += [
        (str(a.params["condition"]), int(a.params["exchanges"]))
        for a in active(state, data, spell)
        if a.kind == "condition" and effects.holds(a.params, seen)
    ]
    for condition, turns in found:
        yield condition, turns, f"{spell.name}: {condition} ({turns})"


class Pendulum(Mine):
    """It comes back every two turns: a block sends it at a foe, harder each time; anything else, and it hits
    the character."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        self._swings(sim, 1)
        return ["A heavy weight of force swings away, and will come back."]

    def _swings(self, sim: Simulation, hits: int | None) -> None:
        note(sim, SWINGS, _now(sim.state) + 2 if hits else None)
        note(sim, FORCE, hits)
        note(sim, AIMED, None)

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if marked(sim.state, SWINGS) and act.target is not None:
            note(sim, AIMED, act.target)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if not marked(sim.state, SWINGS):
            return
        fight = fight_of(sim.state)
        hits, foe = fight.own[FORCE], _aimed(sim.state, fight.own_words.get(AIMED))
        if "guard" not in turn.acts:
            burn(sim, row.params["costs"], row.name)
            self._swings(sim, None)
        elif foe is None:  # Nobody is within reach: it swings on.
            self._swings(sim, hits)
        else:
            lose(sim, foe, hits, row.name)
            self._swings(sim, hits + 1 if hits < row.params["most"] else None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not (left := turns_left(state, fight_of(state).own.get(SWINGS))):
            return []
        when = f"in {turns_word(left - 1)}" if left > 1 else "at the end of this turn, so block"
        return [f"{row.name}: comes back {when}"]


class BurstingDouble(Mine):
    """For as long as a double stands, whoever strikes one is hurt (`illusion.WhichOneIsYou.strays`)."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if illusion.DOUBLES not in running(sim.state, sim.rules.data):
            return []
        mark(sim, illusion.BURSTING)
        return ["The character's doubles fill with force."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        state = sim.state
        if not fight_of(state).own.get(illusion.BURSTING):
            return
        for foe in fight_of(state).standing:
            if foe.own.get(illusion.BURST_ON) == _now(state):
                lose(sim, foe, row.params["hits"], row.name)
        if illusion.doubles_up(state) or marked(state, illusion.MADE):  # Others step out this turn.
            return
        if marked(state, illusion.BURSTING):
            illusion.stand_up(sim, 1)
        else:
            note(sim, illusion.BURSTING, None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        up = fight_of(state).own.get(illusion.BURSTING) and illusion.doubles_up(state)
        return [f"{row.name}: a foe that attacks a double is hurt"] if up else []


class _UsesAThing(Mine):
    """It asks for one kind of what stands beside the character."""

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return conjuring.kinds_up(state)

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return None if conjuring.kinds_up(state) else NOTHING_STANDS


class ThrowWhatStands(_UsesAThing):
    """One thing, gone if it hits, and each does something else."""

    def picked(self, sim: Simulation, row: OwnThing, choice: str) -> None:
        note(sim, THROWN, choice)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        words = {
            conjuring.SWORD: "You throw the sword: it does more damage, and a block doesn't help the foe.",
            conjuring.SHIELD: f"You throw the shield: it knocks the foe down for "
            f"{turns_word(row.params['down'])}, this one included.",
            conjuring.NET: f"You throw the net: the foe can't attack for {turns_word(row.params['held'])}, "
            "this one included.",
        }
        return [words[choice], "If you hit, the thing is gone."] if choice in words else []

    def _thrown(self, state: GameState) -> str | None:
        return fight_of(state).own_words.get(THROWN)

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self.is_mine(skill, row) and self._thrown(state) == conjuring.SWORD

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        if not self.is_mine(skill, row):
            return []
        kind = "sword" if self._thrown(state) == conjuring.SWORD else "hits"
        return [Spend(row.name, "", 0, row.params[kind])]

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        kind = self._thrown(sim.state)
        thing = conjuring.stands(sim.state, kind) if kind is not None else None
        if not blow.hits or thing is None:
            return []
        conjuring.end_thing(sim, thing)
        words = [f"The {conjuring.NAMES[thing.kind]} breaks on {blow.foe.name}."]
        if blow.foe.hp and kind != conjuring.SWORD:
            down = kind == conjuring.SHIELD
            name, turns = (PRONE, row.params["down"]) if down else (HELD, row.params["held"])
            words.append(put(sim, blow.foe, name, turns, f"{row.name}: {name} ({turns})"))
        return words


class TeachASpell(Mine):
    """The creature casts a spell with each of its attacks, for as long as the character pays."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if not summoning.creature(state):
            return NO_CREATURE
        used = LAST_SPELL in fight_of(state).own_words
        return None if used else "you have used no Common attack spell in this fight yet"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        spell = fight_of(sim.state).own_words[LAST_SPELL]
        note(sim, summoning.SPELL, spell)
        return [f"The character's creature learns {self._name(sim.state, sim.rules.data, spell)}."]

    def _name(self, state: GameState, data: GameData, spell: str) -> str:
        skill = skill_data(state, data, spell)
        return skill.name if skill is not None else spell

    def _casts(self, sim: Simulation, row: OwnThing) -> tuple[Foe, Skill] | None:
        """Its attack of this turn has the spell in it, once, if the mana is there."""
        foe = next((f for f in fight_of(sim.state).standing if f.own.get(summoning.CASTS)), None)
        spell = skill_data(sim.state, sim.rules.data, fight_of(sim.state).own_words.get(summoning.SPELL))
        if foe is None:
            return None
        note(sim, summoning.CASTS, None, foe)
        if spell is None or not pay(sim, "mana", prices.now(sim.state, row.params["mana"]), row.name):
            return None
        lose(sim, foe, row.params["hits"], row.name)
        return foe, spell

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """The spell is noted, hit or miss; and a creature sent forward has attacked already."""
        words = []
        if (cast := self._casts(sim, row)) is not None:
            foe, spell = cast
            words = [f"The creature casts {spell.name} too."]
            words += [put(sim, foe, *left) for left in _leaves(sim, spell, foe) if foe.hp]
        if act.kind == "attack" and act.skill is not None and _is_common_spell(act.skill):
            note(sim, LAST_SPELL, act.skill.id)
        return words

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        if (cast := self._casts(sim, row)) is None:
            return []
        foe, spell = cast
        return [Later(foe, *left) for left in _leaves(sim, spell, foe) if foe.hp]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        spell = fight_of(state).own_words.get(summoning.SPELL)
        if spell is None or not summoning.creature(state):
            return []
        name = self._name(state, data, spell)
        cost = prices.now(state, row.params["mana"])
        return [f"{row.name}: your creature casts {name} when it attacks, {cost} mana"]


class BuriedSpell(Mine):
    """A spell that waits in the sand for the first foe about to attack."""

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return tuple(s.id for s in _common_spells(state, data))

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if BURIED in fight_of(state).own_words:
            return "a spell is buried already"
        return None if _common_spells(state, data) else "you have no Common attack spell to bury"

    def order_price(
        self, state: GameState, data: GameData, row: OwnThing, choice: str
    ) -> tuple[str, int] | None:
        spell = skill_data(state, data, choice)
        return ("mana", prices.now(state, spell.cost)) if spell is not None and spell.cost else None

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        spell = skill_data(state, data, choice)
        return [f"You bury {spell.name}."] if spell is not None else []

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
        note(sim, BURIED, choice)
        mark(sim, BURIED_AT)
        return ["The sand closes over a spell."]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """The hit leaves the attack coming; what the spell leaves on the foe may not."""
        state, data = sim.state, sim.rules.data
        spell = skill_data(state, data, fight_of(state).own_words.get(BURIED))
        if spell is None or not act.last or marked(state, BURIED_AT):
            return []
        foe = next((f for f in fight_of(state).reachable if points_of(state, data, f) > 0), None)
        if foe is None:
            return []
        note(sim, BURIED, None)
        note(sim, SPRUNG, _now(state), foe)
        mark(sim, arcane.CAST)
        lose(sim, foe, row.params["hits"], row.name)
        words = [f"{foe.name} steps on {spell.name}, buried in the sand."]
        return words + [put(sim, foe, *left) for left in _leaves(sim, spell, foe) if foe.hp]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        cut = foe.own.get(SPRUNG) == _now(state)
        return percent * (100 - row.params["cut"]) // 100 if cut else percent

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        spell = skill_data(state, data, fight_of(state).own_words.get(BURIED))
        return [f"{row.name}: {spell.name} waits for the first foe that attacks you"] if spell else []


class _NeedsDoses(Mine):
    """It leans on Doses That Add Up."""

    def _path(self, state: GameState, data: GameData) -> OwnThing | None:
        return running(state, data).get(poison.DOSE)


class BrewPoison(_NeedsDoses):
    """Doses for mana, with no hit."""

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        return (ONE_DOSE, TWO_DOSES) if self._path(state, data) is not None else ()

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if self._path(state, data) is not None and helped_at(fight_of(state)) is None:
            return "no foe is within reach"
        return None

    def _doses(self, choice: str | None) -> int:
        return {ONE_DOSE: 1, TWO_DOSES: 2}.get(choice or "", 0)

    def order_price(
        self, state: GameState, data: GameData, row: OwnThing, choice: str
    ) -> tuple[str, int] | None:
        return "mana", prices.now(state, row.params["mana"]) * self._doses(choice)

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return [f"The foe you name, or else the first one, gets {choice} of poison."]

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
        foe = _aimed(sim.state, target)
        if not self.is_mine(skill, row) or foe is None or not self._doses(choice):
            return []
        return [poison.give(sim, foe, self._doses(choice))]


class ImaginaryPoison(_NeedsDoses):
    """Doses that count only while the foe believes in them, and that never kill one that can give in."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not blow.foe.hp or self._path(sim.state, sim.rules.data) is None:
            return []
        note(sim, BELIEVES, _now(sim.state) + row.params["exchanges"] - 1, blow.foe)
        return [f"{blow.foe.name} is sure that it has been poisoned."]

    def _faints(self, sim: Simulation, row: OwnThing) -> list[str]:
        path, words = self._path(sim.state, sim.rules.data), []
        if path is None:
            return []
        size = foe_hp.hit(sim.state, sim.rules.data)
        for foe in fight_of(sim.state).reachable:
            doses = foe.own.get(poison.DOSES, 0) + row.params["doses"]
            enough = doses * size * path.params["worth"] >= 100 * foe.hp
            if foe.ours or not enough or not turns_left(sim.state, foe.own.get(BELIEVES)):
                continue
            if gives_in(sim, foe):
                words.append(f"{foe.name} believes that the poison is killing it, and faints.")
            else:
                foe_hp.fell(sim, foe, source=SOURCE, tag="poison that it only believes in")
                words.append(f"{foe.name} believes in the poison so much that it falls.")
        return words

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        return self._faints(sim, row)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._faints(sim, row)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return (
            {"doses it believes in": row.params["doses"]} if turns_left(state, foe.own.get(BELIEVES)) else {}
        )


class PoisonedLongAgo(_NeedsDoses):
    """As many doses as the fight has lasted turns, once for each foe. The path leaves the first of them, as
    it does for any good hit."""

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, more = blow.foe, min(row.params["most"], _now(sim.state)) - 1
        late = self._path(sim.state, sim.rules.data) is None or foe.own.get(LONG_AGO)
        if not blow.hits or not foe.hp or late:
            return []
        note(sim, LONG_AGO, 1, foe)
        return [poison.give(sim, foe, more)] if more else []


class Hourglass(Mine):
    """The turns it runs weaken what attacks the character; turned over, it gives as many turns back."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        own = fight_of(state).own
        up = own.get(GLASS) or turns_left(state, own.get(TURNED))
        return "your hourglass is still at work" if up else None

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, GLASS)
        return ["An hourglass stands beside the character, and its sand runs."]

    def _ran(self, state: GameState, row: OwnThing) -> int:
        """The full turns it has run."""
        since = fight_of(state).own.get(GLASS)
        return min(row.params["most"], _now(state) - since) if since is not None else 0

    def _runs(self, state: GameState, row: OwnThing) -> int:
        """The turns it still runs, this one too."""
        since = fight_of(state).own.get(GLASS)
        return turns_left(state, since + row.params["most"] - 1) if since is not None else 0

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (TURN_IT,) if self._ran(state, row) else ()

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        if choice != TURN_IT:
            return []
        long = turns_word(self._ran(state, row))
        return [f"You turn the hourglass over: for {long}, this one included, your attacks do more damage."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice != TURN_IT:
            return []
        note(sim, TURNED, _now(sim.state) + self._ran(sim.state, row) - 1)
        note(sim, GLASS, None)
        return ["The character turns the hourglass over."]

    def blow(self, state: GameState, data: GameData, row: OwnThing, foe: Foe, percent: int) -> int:
        return percent * (100 - row.params["less"]) // 100 if self._runs(state, row) else percent

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        back = turns_left(state, fight_of(state).own.get(TURNED))
        return [Spend(row.name, "", 0, row.params["hits"])] if back else []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if back := turns_left(state, fight_of(state).own.get(TURNED)):
            return [f"{row.name}: your attacks do more damage, {turns_word(back)}"]
        if fight_of(state).own.get(GLASS) is None:
            return []
        runs, ran = self._runs(state, row), self._ran(state, row)
        said = [f"attacks on you do {row.params['less']} % less, {turns_word(runs)}"] if runs else []
        said += [f"turn it over for {turns_word(ran)} of harder attacks"] if ran else []
        return [f"{row.name}: {'; '.join(said)}"]


class SandCopy(_UsesAThing):
    """One more of what stands, for one use. The three are not counted with it, and a fourth never ends it.
    A shield and a net wait in the path's own rule (`conjuring.ThingsThatStand`)."""

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        words = {
            conjuring.SWORD: "A sword of sand attacks once, at the end of next turn.",
            conjuring.SHIELD: "A shield of sand takes half the damage of the next attack on you.",
            conjuring.NET: "A net of sand falls on the next foe that is about to make a heavy attack.",
        }
        return [words[choice]] if choice in words else []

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
        if not self.is_mine(skill, row) or choice is None:
            return []
        if choice == conjuring.SWORD:
            note(sim, SAND_SWORD, _now(sim.state) + 1)
        else:
            key = conjuring.SAND_SHIELD if choice == conjuring.SHIELD else conjuring.SAND_NET
            note(sim, key, fight_of(sim.state).own.get(key, 0) + 1)
        return [f"A {choice} of sand rises beside the character."]

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        foe = helped_at(fight_of(sim.state))
        if marked(sim.state, SAND_SWORD) and foe is not None:
            lose(sim, foe, row.params["hits"], row.name)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        own = fight_of(state).own
        up = [
            *(["sword"] if turns_left(state, own.get(SAND_SWORD)) else []),
            *(["shield"] * own.get(conjuring.SAND_SHIELD, 0)),
            *(["net"] * own.get(conjuring.SAND_NET, 0)),
        ]
        return [f"Made of sand, for one use: {', '.join(up)}"] if up else []


class ArmYourCreature(Mine):
    """A sword and a shield work in the creature's own rule (`summoning.py`); a net closes at a turn's end."""

    def options(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> tuple[str, ...]:
        if state.fight is None or not summoning.creature(state):
            return ()
        held = {conjuring.SWORD: summoning.HAS_SWORD, conjuring.NET: summoning.HAS_NET}
        return tuple(k for k in conjuring.KINDS if not state.fight.own.get(held.get(k, "")))

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return None if summoning.creature(state) else NO_CREATURE

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        words = {
            conjuring.SWORD: "Your creature gets a sword: its next attack does more damage.",
            conjuring.SHIELD: "Your creature gets a shield: it can protect you 1 more time.",
            conjuring.NET: "Your creature gets a net: the next foe it protects you from can't attack on the "
            "turn after.",
        }
        return [words[choice]] if choice in words else []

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
        if choice == conjuring.SHIELD:
            note(sim, summoning.USES, fight_of(sim.state).own[summoning.USES] + 1)
        elif choice == conjuring.SWORD:
            note(sim, summoning.HAS_SWORD, row.params["hits"])
        else:
            note(sim, summoning.HAS_NET, 1)
        return [f"The character makes a {choice} for the creature."]

    def _caught(self, state: GameState) -> Foe | None:
        return next((f for f in fight_of(state).standing if f.own.get(summoning.CAUGHT) == _now(state)), None)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Here, as the creature may go home at this very moment. A foe that can't be stopped again yet leaves
        the net for the next one."""
        if (foe := self._caught(sim.state)) is None:
            return
        if can_stop(sim, foe):
            note(sim, summoning.HAS_NET, None)
        else:
            note(sim, summoning.CAUGHT, None, foe)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        foe, turns = self._caught(sim.state), row.params["held"]
        return [Later(foe, HELD, turns, f"{row.name}: {HELD} ({turns})")] if foe is not None else []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        own = fight_of(state).own
        has = [
            *(["a sword"] if own.get(summoning.HAS_SWORD) else []),
            *(["a net"] if own.get(summoning.HAS_NET) else []),
        ]
        return [f"Your creature holds {' and '.join(has)}"] if has else []


class TakeItsTurn(Mine):
    """Another move, for which the creature stands still."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if not summoning.creature(state):
            return NO_CREATURE
        if summoning.still(state):
            return "your creature stands still in time already"
        return "a second move can't take a turn" if fight_of(state).extra_move else None

    def again(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str | None:
        if act.kind != "attack" or not self.is_mine(act.skill, row):
            return None
        return "Your creature stands still in time, and you make another move now"

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.again == row.id:
            note(sim, summoning.STILL, _now(sim.state) + row.params["exchanges"] - 1)
        return []


class HeldEdge(Mine):
    """A blade that waits one turn: for the first attack, or else it turns back into mana (MF21.S7d, D-309).
    The mark is the turn it is for, under the key that ChatGPT's version uses."""

    def _waits(self, state: GameState, row: OwnThing) -> bool:
        return marked(state, row.id)

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, row.id, _now(sim.state) + 1)
        return ["A blade of mana hangs beside the character, and waits for next turn."]

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._waits(state, row)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        return [Spend(row.name, "", 0, row.params["hits"])] if self._waits(state, row) else []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind != "attack" or not self._waits(sim.state, row):
            return []
        note(sim, row.id, None)
        words = ["The blade that waited goes with the attack, and is gone."]
        recall = techniques.ready(sim.state, sim.rules.data, row.id)
        if recall is not None and act.outcome is Outcome.FAILURE:
            words.append(gain_mana(sim, prices.now(sim.state, recall.params["mana"]), recall.name))
        return words

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if self._waits(sim.state, row):
            note(sim, row.id, None)
            gain_mana(sim, self._back(sim.state, row), row.name)

    def _back(self, state: GameState, row: OwnThing) -> int:
        return prices.now(state, row.params["mana"])

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        if not self._waits(state, row):
            return []
        back = self._back(state, row)
        return [f"{row.name}: attack now to get past a block and do more, or get up to {back} mana back"]


RULES: dict[str, Joined] = {
    "pendulum": Pendulum(),
    "bursting_double": BurstingDouble(),
    "throw_what_stands": ThrowWhatStands(),
    "teach_a_spell": TeachASpell(),
    "buried_spell": BuriedSpell(),
    "brew_poison": BrewPoison(),
    "imaginary_poison": ImaginaryPoison(),
    "poisoned_long_ago": PoisonedLongAgo(),
    "hourglass": Hourglass(),
    "sand_copy": SandCopy(),
    "arm_your_creature": ArmYourCreature(),
    "take_its_turn": TakeItsTurn(),
    "held_edge": HeldEdge(),
}
