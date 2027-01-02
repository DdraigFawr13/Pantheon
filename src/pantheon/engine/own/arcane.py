"""Arcane (MF15.S3, D-247; docs/specs/affinity-arcane.md). Its rows: `world/data/affinities/arcane.yaml`.

Spells in a Row: each turn in a row with a spell of any affinity builds power, which makes spells better and
dearer; a turn without one loses it all. Mana You Pour In: more mana into an Arcane attack for more hits, lost
if it misses.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own. A spell is
a skill that costs mana, and Charged Blade.
"""

from __future__ import annotations

from pantheon.engine import prices, techniques
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import HIT_FORMS, Active, Spend
from pantheon.engine.own.joined import Joined, Mine, NextHit
from pantheon.engine.own.parts import (
    CAP,
    CHOSEN,
    Act,
    Blow,
    Check,
    Found,
    Path,
    Turn,
    burn,
    chosen,
    doing,
    fight_of,
    gain_mana,
    lose,
    mark,
    marked,
    met,
    move_stock,
    note,
    pay,
    put,
    remember,
    running,
    share_of,
    turns_left,
    turns_word,
)
from pantheon.engine.state import OWN, Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import skill_data
from pantheon.world.schemas import GameData, OwnThing, Skill

ARCANE, POWER, BURNING = "arcane", "power", "burning"
CHARGED, RELEASE = "charged_blade", "release_power"
CAST, GATHERED, LET_OUT = "arcane_cast", "arcane_gathered", "arcane_let_out"  # The turn each was done in.
COOL = "arcane_cool"  # The last turn in which power makes no spell dearer.
POUR = "pour_"  # Before a number of measures: what may be chosen with an Arcane attack.
# How many measures, the turn they are for, and the turn any were poured in.
POURED, POURED_IN, FED = "arcane_poured", "arcane_poured_in", "arcane_fed"
SHIELD = "arcane_shield"  # The percent of a hurt that mana pays, for the rest of the fight.
CIRCLES = "arcane_circles"
WAITS, WAITS_FROM = "arcane_ward", "arcane_ward_from"  # The percent that waits, and since when.
SHAPED = "arcane_shape"
SECOND, THROUGH, FREE = "second_foe", "through_block", "no_mana"  # What Shape a Spell asks.
BEAM = "arcane_beam"  # On a foe: the last turn the beam hit it.
TWO, TWO_NOW = "arcane_two", "arcane_two_now"  # The turn of two spells; its second move has come.
BOTTLE = "bottle"  # The order that throws it.
EMPTIES = ("throw", "give", "pour")  # How a use outside a fight begins that empties the bottle.


def _now(state: GameState) -> int:
    return fight_of(state).exchange


def _power(state: GameState) -> int:
    return fight_of(state).counts.get(POWER, 0)


def _costs_mana(skill: Skill | None) -> bool:
    return skill is not None and skill.pool == "mana"


def is_spell(skill: Skill | None) -> bool:
    """Whether it counts for spells in a row. Charged Blade does, but gains nothing from power itself."""
    return _costs_mana(skill) or (skill is not None and skill.id == CHARGED)


def strikes(skill: Skill | None) -> bool:
    """Whether it is an attack spell."""
    return _costs_mana(skill) and skill is not None and skill.form in HIT_FORMS


def _is_arcane(skill: Skill | None) -> bool:
    return skill is not None and ARCANE in skill.affinities


# The paths --------------------------------------------------------------------------------------------------


class InARow(Path):
    """A spell each turn: surer, dearer, and at the most power one hit more."""

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        return "you have no power to release" if skill.id == RELEASE and not _power(state) else None

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        if state.fight is None or check.move != "attack" or check.skill is None:
            return 0
        skill = skill_data(state, data, check.skill)
        return row.params["attack"] * _power(state) if _costs_mana(skill) else 0

    def price(self, state: GameState, data: GameData, row: OwnThing, skill: Skill, cost: int) -> int:
        """What costs nothing now stays free."""
        if skill.pool != "mana" or not cost or turns_left(state, fight_of(state).own.get(COOL)):
            return cost
        return cost + prices.now(state, row.params["cost"]) * _power(state)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        power = _power(state)
        if (release := doing(acts, RELEASE)) is not None:
            return [Spend(release.effect.name, POWER, power, power)] if power else []
        full = _costs_mana(skill) and power >= data.counts[POWER].max
        return [Spend(row.name, "", 0, row.params["full"])] if full else []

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
        if doing(acts, "gather_power") is not None:
            mark(sim, GATHERED)
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.skill is not None and act.skill.id == RELEASE and act.kind == "attack":
            mark(sim, LET_OUT)
        return []

    def _note_spells(self, sim: Simulation, found: Found) -> None:
        state, data = sim.state, sim.rules.data
        if any(is_spell(skill_data(state, data, s)) for s in found.used) or _landed(sim):
            mark(sim, CAST)

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        self._note_spells(sim, found)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """Letting the power out builds none, also when it misses and all of it is still there."""
        self._note_spells(sim, turn.found)
        state, held = sim.state, _power(sim.state)
        if not marked(state, CAST):
            move_stock(sim, row, 0, "No spell this turn. ")
        elif not marked(state, LET_OUT):
            gathered = sim.rules.data.effect_of("own_gather_power")
            more = row.params["gain"]
            if marked(state, GATHERED) and gathered is not None:
                more = int(str(gathered.params["gain"]))
            if marked(state, FED) and met(state, sim.rules.data, ARCANE):
                pour = next(t for t in sim.rules.data.own_things if t.id == "pour")
                more += pour.params["gain"]
            move_stock(sim, row, held + more)


def _landed(sim: Simulation) -> bool:
    """Whether a long spell landed in this turn: it was paid for in an earlier one (D-210)."""
    for type_, p in reversed(sim.events):
        if type_ == "exchange_ended":
            return False
        if type_ == "casting_ended" and p["why"] == "landed":
            return is_spell(skill_data(sim.state, sim.rules.data, str(p["skill"])))
    return False


class Pour(Path):
    """More mana into an Arcane attack, a hit for each measure."""

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return tuple(f"{POUR}{n}" for n in range(1, row.params["most"] + 1))

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        if move != "attack" or skill is None or not _is_arcane(skill):
            return "you can pour mana only into an attack with an Arcane skill"
        room = CAP - _from_power(state, data, skill)
        if int(choice.removeprefix(POUR)) * row.params["hits"] <= room:
            return None
        if not room:
            return "your power already gives this attack all the hits it can take, so more mana would be lost"
        return f"with your power, this attack has room for {POUR}{room // row.params['hits']} at most"

    def order_price(
        self, state: GameState, data: GameData, row: OwnThing, choice: str
    ) -> tuple[str, int] | None:
        return "mana", prices.now(state, row.params["mana"]) * int(choice.removeprefix(POUR))

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return ["You pour more mana into this attack. If it misses, that mana is lost."]

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice is not None:
            note(sim, POURED, int(choice.removeprefix(POUR)))
            mark(sim, POURED_IN)
            mark(sim, FED)
        elif not any(k.startswith(CHOSEN) for k in fight_of(sim.state).own_words):  # A move of its own.
            note(sim, POURED_IN, None)
        return []

    def _measures(self, state: GameState) -> int:
        return fight_of(state).own.get(POURED, 0) if marked(state, POURED_IN) else 0

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        n = self._measures(state) if _is_arcane(skill) else 0
        return [Spend(row.name, "", 0, n * row.params["hits"])] if n else []

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        storm = doing(blow.acts, "arcane_storm")
        if storm is None or not blow.hits or not self._measures(sim.state):
            return []
        for foe in [f for f in fight_of(sim.state).reachable if f is not blow.foe]:
            lose(sim, foe, int(storm.params["others"]), storm.effect.name)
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
        shield = doing(acts, "mana_shield")
        if shield is None:
            return []
        note(sim, SHIELD, int(shield.params["percent"]))
        return ["From now on the character's mana takes part of every hurt."]

    def pays_hp(self, sim: Simulation, row: OwnThing, amount: int) -> tuple[int, str]:
        share = amount * fight_of(sim.state).own.get(SHIELD, 0) // 100
        share = min(share, max(0, sim.state.mana))
        if share <= 0 or not pay(sim, "mana", share, "Mana Shield"):
            return 0, ""
        return share, f"Mana Shield takes {share} HP of it, for {share} mana."

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        most, p = CAP // row.params["hits"], row.params
        said = f"With an Arcane attack, choice {POUR}1 to {POUR}{min(most, p['most'])}: {p['mana']} mana each"
        percent = fight_of(state).own.get(SHIELD)
        shield = [f"Mana Shield: {percent} % of the HP attacks take comes out of your mana"]
        return [*(shield if percent else []), said]


def _from_power(state: GameState, data: GameData, skill: Skill) -> int:
    """The hits that Spells in a Row gives this attack now, of the few that all the rules may add."""
    row = running(state, data).get("in_a_row")
    if row is None:
        return 0
    power = _power(state)
    if skill.id == RELEASE:
        return min(CAP, power)
    return row.params["full"] if _costs_mana(skill) and power >= data.counts[POWER].max else 0


# Skills with a rule of their own ----------------------------------------------------------------------------


class ArcaneBolt(NextHit):
    """A miss isn't lost: it circles until the next good hit."""

    key = CIRCLES

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        """Crossfire (D-270)."""
        circles = skill is None and bool(fight_of(state).own.get(CIRCLES))
        return circles and techniques.ready(state, data, row.id) is not None

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        missed = act.kind == "attack" and act.outcome is Outcome.FAILURE and self.is_mine(act.skill, row)
        if not missed or fight_of(sim.state).own.get(CIRCLES):
            return []
        note(sim, CIRCLES, 1)
        return ["The bolt isn't lost: it circles and waits."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        up = fight_of(state).own.get(CIRCLES)
        if not up:
            return []
        past = ". A plain attack gets past a block" if techniques.ready(state, data, row.id) else ""
        return [f"{row.name}: a bolt circles, your next good hit does more{past}"]


class ArcaneWard(Mine):
    """A block nobody tested waits for the first turn with an attack."""

    def _waits(self, state: GameState) -> int:
        own = fight_of(state).own
        return own.get(WAITS, 0) if own.get(WAITS_FROM, _now(state)) < _now(state) else 0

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
        if self.is_mine(skill, row) and outcome is not Outcome.FAILURE:  # A failure leaves an older one.
            made = next(p for t, p in reversed(sim.events) if t == "form_applied" and p["skill"] == row.id)
            note(sim, WAITS, int(made["block_percent"]))
            mark(sim, WAITS_FROM)
        return []

    def block(self, sim: Simulation, row: OwnThing, acts: frozenset[str]) -> tuple[int, str]:
        percent = self._waits(sim.state)
        return percent, f"The {row.name} that waited takes {percent} percent of what comes."

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if turn.hitters:
            note(sim, WAITS, None)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        percent = self._waits(state)
        return [f"{row.name} waits: {percent} % off the next attacks on you"] if percent else []


class ManaBlade(Mine):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        low = sim.state.mana * 4 <= sim.state.max_mana  # Before the hit gives any back.
        words = [gain_mana(sim, prices.now(sim.state, row.params["mana"]), row.name)]
        if low and (deep := techniques.ready(sim.state, sim.rules.data, row.id)):
            words.append(gain_mana(sim, prices.now(sim.state, deep.params["mana"]), deep.name))
        return words


class DrawInMana(Mine):
    """Mana from the air in a fight; outside one, a magic thing that sleeps until tomorrow."""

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
        if not self.is_mine(skill, row) or outcome is Outcome.FAILURE:
            return []
        return [gain_mana(sim, share_of(sim.state.max_mana, row.params["percent"]), row.name)]

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        thing = target.strip()
        remember(sim, row, f"{row.name}: {thing} is dry", thing=thing, day=sim.state.day)
        return f"One magic thing the character touches stops working until tomorrow: {thing}."

    def lasts(self, state: GameState, row: OwnThing) -> str:
        kept = state.skill_notes.get(row.id, {})
        return f"This has no magic until tomorrow: {kept['thing']}." if kept.get("day") == state.day else ""


class ManaStep(Mine):
    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return f"The air holds the character for up to {row.params['steps']} steps: {target}."


class ShapeASpell(Mine):
    """What the next attack spell does, of any affinity, hit or miss."""

    def choices(self, skill: Skill) -> tuple[str, ...]:
        return SECOND, THROUGH, FREE

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        does = {
            SECOND: "also hits a second foe, even one that blocks",
            THROUGH: "works even if the foe is blocking",
            FREE: "costs no mana",
        }
        return [f"Your next attack spell {does[choice]}."]

    def _shape(self, state: GameState, skill: Skill | None) -> str:
        return fight_of(state).own_words.get(SHAPED, "") if strikes(skill) else ""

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
        if self.is_mine(skill, row):
            note(sim, SHAPED, choice)
        return []

    def price(self, state: GameState, data: GameData, row: OwnThing, skill: Skill, cost: int) -> int:
        return 0 if self._shape(state, skill) == FREE and skill.pool == "mana" else cost

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self._shape(state, skill) == THROUGH

    def goes_on(self, state: GameState, row: OwnThing, skill: Skill, acts: list[Active]) -> bool:
        return self._shape(state, skill) == SECOND

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if self._shape(sim.state, blow.skill) == SECOND:
            for other in fight_of(sim.state).others(blow.foe.id, sim.also)[:1]:
                lose(sim, other, row.params["hits"], row.name)
        return []

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.kind == "attack" and strikes(act.skill):
            note(sim, SHAPED, None)
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        does = {
            SECOND: "also hits a second foe",
            THROUGH: "goes through a block",
            FREE: "costs no mana",
        }
        shape = fight_of(state).own_words.get(SHAPED)
        return [f"{row.name}: your next attack spell {does[shape]}"] if shape else []


class BurstMagic(Mine):
    """Sets off a condition that one of the character's skills left on the foe."""

    def asks_of(self, state: GameState, data: GameData, skill: Skill, foe: Foe) -> tuple[str, ...]:
        left = tuple(sorted(self._left(foe)))
        return left if len(left) > 1 else ()

    def _left(self, foe: Foe) -> list[str]:
        """Only conditions: what a path keeps on a foe ends by that path's own rule."""
        return [m for m in foe.left_by if not m.startswith(OWN) and foe.conditions.get(m)]

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        lit = self.is_mine(skill, row) and self._left(foe)
        return [Spend(row.name, "", 0, row.params["hits"])] if lit else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """What the foe had before the hit; the hit itself may have ended it already."""
        had = sorted(m for m in self._left(blow.foe) if m in blow.seen.conditions)
        gone = chosen(sim.state, row.id) or next(iter(had), None)
        if not blow.hits or gone not in had:
            return []
        sim.emit("condition_ended", {"foe": blow.foe.id, "name": blow.foe.name, "condition": gone})
        known = sim.rules.data.condition_of(gone)
        return [f"What was left on {blow.foe.name} bursts: {known.name if known is not None else gone}."]


class ArcaneBeam(Mine):
    """Held on the same foe, it burns deeper."""

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        again = self.is_mine(skill, row) and foe.own.get(BEAM) == _now(state) - 1
        return [Spend(row.name, "", 0, row.params["hits"])] if again else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.hits and blow.foe.hp:
            note(sim, BEAM, _now(sim.state), blow.foe)
        return []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"in your beam": 1} if foe.own.get(BEAM) == _now(state) - 1 else {}


class DrainMagic(Mine):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        back = share_of(sim.state.max_mana, row.params["percent"])
        return [gain_mana(sim, back, row.name)] if blow.hits else []


class SeekingBolt(Mine):
    def sure(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        move: str,
        skill: str | None,
        target: str | None,
    ) -> bool:
        return move == "attack" and skill == row.id

    def ignores_guard(
        self, state: GameState, data: GameData, row: OwnThing, foe: Foe, skill: Skill | None
    ) -> bool:
        return self.is_mine(skill, row)


class SpellInABottle(Mine):
    """One Common attack spell, paid for when it is bottled and thrown once for nothing."""

    def _held(self, state: GameState) -> str | None:
        held = state.skill_notes.get("spell_in_a_bottle", {}).get("spell")
        return str(held) if held is not None else None

    def _fits(self, state: GameState, data: GameData) -> dict[str, Skill]:
        """The spells that go into a bottle: with no choice to make as they are cast, and no limit."""
        from pantheon.engine.own import joined  # The rules of every skill, which take in this module's.

        found = {}
        for skill_id in state.usable_skills:
            skill = skill_data(state, data, skill_id)
            if skill is None or not strikes(skill) or skill.rarity != "common" or skill.pool != "mana":
                continue
            if skill.limit is None and not joined.rule_of(skill).choices(skill):
                found[skill_id] = skill
        return found

    def _named(self, state: GameState, data: GameData, target: str) -> Skill | None:
        said = target.strip().casefold()
        return next((s for i, s in self._fits(state, data).items() if said in (i, s.name.casefold())), None)

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        if self._empties(target):
            return None if self._held(state) else "you have no spell in a bottle"
        if self._held(state):
            return "you can have one bottle at a time: throw it or give it away first"
        if self._named(state, data, target) is None:
            names = [s.name for s in self._fits(state, data).values()]
            fits = f"one of {names}" if names else "a Common attack spell, and you know none"
            return f"name the spell to put in the bottle as the target: {fits}"
        return None

    def _empties(self, target: str) -> bool:
        return target.strip().casefold().startswith(EMPTIES)

    def free_use(self, state: GameState, row: OwnThing, target: str) -> bool:
        return self._empties(target) and self._held(state) is not None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        state, data = sim.state, sim.rules.data
        if self._empties(target):
            name = self._name(sim)
            remember(sim, row, f"{row.name}: the bottle with {name} is gone", spell=None)
            return f"The bottle with {name} leaves the character's hands: {target}. It works once."
        spell = self._named(state, data, target)
        assert spell is not None
        remember(sim, row, f"{row.name}: {spell.name}", spell=spell.id)
        return f"{spell.name} waits in a bottle. Anyone can throw it, once, for no mana."

    def _name(self, sim: Simulation) -> str:
        held = self._held(sim.state) or ""
        skill = skill_data(sim.state, sim.rules.data, held)
        return skill.name if skill is not None else held

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return (BOTTLE,) if self._held(state) else ()

    def no_order(
        self, state: GameState, data: GameData, row: OwnThing, choice: str, skill: Skill | None, move: str
    ) -> str | None:
        held = self._held(state)
        if move == "attack" and skill is not None and skill.id == held:
            return None
        return f"the bottle holds {held}: throw it with move attack and that skill"

    def choice_words(self, state: GameState, data: GameData, row: OwnThing, choice: str) -> list[str]:
        return ["You throw the bottle, so this spell costs no mana. The bottle is used up even if it misses."]

    def covers(self, state: GameState, row: OwnThing, skill: Skill, choice: str) -> bool:
        return choice == BOTTLE and skill.id == self._held(state)

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice != BOTTLE:
            return []
        name = self._name(sim)
        remember(sim, row, f"{row.name}: the bottle with {name} is thrown", spell=None)
        return [f"The bottle breaks, and {name} comes out."]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        held = self._held(state)
        skill = skill_data(state, data, held) if held is not None else None
        name = skill.name if skill is not None else held
        return [f"{row.name}: attack with {name}, choice {BOTTLE}, for no mana"] if held else []

    def lasts(self, state: GameState, row: OwnThing) -> str:
        held = self._held(state)
        return f"A bottle holds the skill {held.replace('_', ' ')}." if held else ""


# Joined skills ----------------------------------------------------------------------------------------------


class Spellfire(Mine):
    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if blow.felled:
            return []
        full = _power(sim.state) >= sim.rules.data.counts[POWER].max
        turns = row.params["full" if full else "exchanges"]
        return [put(sim, blow.foe, BURNING, turns, f"{row.name}: {BURNING} ({turns})")]


class CoolHead(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, COOL, _now(sim.state) + row.params["turns"])
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        left = min(turns_left(state, fight_of(state).own.get(COOL)), row.params["turns"])
        return [f"{row.name}: power doesn't raise the cost for {turns_word(left)}"] if left else []


class TwoSpellsAtOnce(Joined):
    """A second Common spell next turn, before any foe attacks."""

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        note(sim, TWO, _now(sim.state) + 1)
        return []

    def _fits(self, skill: Skill | None) -> bool:
        return skill is not None and skill.pool == "mana" and skill.rarity == "common"

    def again(self, state: GameState, data: GameData, row: OwnThing, act: Act) -> str | None:
        if not marked(state, TWO) or not self._fits(act.skill):
            return None
        return f"{row.name}: you can cast one more Common spell"

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        if act.again == row.id:
            mark(sim, TWO_NOW)
        return []

    def bars_skill(self, state: GameState, row: OwnThing, skill: Skill) -> str | None:
        """A move with no skill is left, for one with no mana for a second spell."""
        if state.fight is None or not marked(state, TWO_NOW) or self._fits(skill):
            return None
        return "your second spell this turn must be a Common one that costs mana"

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return [f"{row.name}: two Common spells this turn"] if marked(state, TWO) else []


class BloodForMana(Joined):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        if state.hp <= 1:
            return "you have no health left to pay with"
        return None if state.mana_spent > 0 else "your mana is full"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        lost = burn(sim, row.params["pay"], row.name, price=True)
        back = gain_mana(sim, share_of(sim.state.max_mana, row.params["percent"]), row.name)
        return [f"{row.name} costs the character {lost} HP.", back]


RULES: dict[str, Path] = {"in_a_row": InARow(), "pour": Pour()}
SKILLS: dict[str, Path] = {
    "arcane_bolt": ArcaneBolt(),
    "arcane_ward": ArcaneWard(),
    "mana_blade": ManaBlade(),
    "draw_in_mana": DrawInMana(),
    "mana_step": ManaStep(),
    "shape_a_spell": ShapeASpell(),
    "burst_magic": BurstMagic(),
    "arcane_beam": ArcaneBeam(),
    "drain_magic": DrainMagic(),
    "seeking_bolt": SeekingBolt(),
    "spell_in_a_bottle": SpellInABottle(),
    "spellfire": Spellfire(),
    CHARGED: Joined(),  # That it counts as a spell is `is_spell`'s to say.
    "cool_head": CoolHead(),
    "two_spells_at_once": TwoSpellsAtOnce(),
    "blood_for_mana": BloodForMana(),
}
