"""Poison (MF15.S4, D-247; docs/specs/affinity-poison.md). Rows are in `world/data/affinities/poison.yaml`.

Doses that add up: good hits leave doses in a foe, and once they count for as much HP as it has left, it
drops.
The poison in you: drunk on purpose, it makes attacks surer and costs HP, until it is given away.

`RULES` holds its paths, by the id of their rows, and `SKILLS` the skills with a rule of their own.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import effects, foe_hp, rare_story
from pantheon.engine.checks import Outcome
from pantheon.engine.effects import Active, Spend
from pantheon.engine.magic import HELD
from pantheon.engine.own.joined import BLEEDING, Joined
from pantheon.engine.own.light import LEAVES
from pantheon.engine.own.parts import (
    SOURCE,
    Act,
    Blow,
    Check,
    Found,
    Later,
    Path,
    Turn,
    aimed,
    burn,
    chosen,
    doing,
    fight_of,
    heal,
    lengthen,
    lose,
    mark,
    marked,
    may_stop,
    met,
    move_stock,
    note,
    on_foes,
    put,
    remember,
    running,
)
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import GameData, OwnThing, Skill

DOSE, VENOM = "dose", "venom"  # The two paths.
DOSES = "doses"  # How many are in a foe, in its `own`.
COATED = "poisoned_weapon"  # On the fight: how many more each good hit leaves.
POISONED, BURNING, CHILLED = "poisoned", "burning", "chilled"
SPORES = "t2_greenwarden_sporefall"
OLDER = (  # Skills of other affinities that poison: each foe they poison gets 1 dose too, once a use.
    "viper_spit", "puffball", "t2_greenwarden_nettle", "t2_greenwarden_fester", "t2_hearthwright_bad_batch",
    SPORES,
)  # fmt: skip
NEXT, AFTER = "next turn", "the turn after"  # What Delayed Poison asks.
VIAL = "vial"  # Collect Poison: the exchange a vial is put on the attack of, and which one, on the fight.
HOUR = 60  # Minutes that Contact Poison works for once it is touched.


# Doses That Add Up ------------------------------------------------------------------------------------------


def give(sim: Simulation, foe: Foe, more: int) -> str:
    """Leave this many more doses in a foe. Returns the words."""
    to = foe.own.get(DOSES, 0) + more
    said = f"Doses of poison in {foe.name}: {to}"
    note(sim, DOSES, to, foe, tag=said)
    return f"{said}."


def _poisoned_with_it(sim: Simulation, foe: Foe) -> list[Foe]:
    """The other foes that the skill now in use has poisoned."""
    found = set()
    for type_, p in reversed(sim.events):
        if type_ in ("skill_spent", "exchange_ended"):
            break
        if type_ == "condition_applied" and p["condition"] == POISONED:
            found.add(p["foe"])
    return [f for f in fight_of(sim.state).reachable if f.id in found and f is not foe]


class Dose(Path):
    fed = True

    def skill_not_on(
        self, state: GameState, data: GameData, row: OwnThing, skill: Skill, foe: Foe
    ) -> str | None:
        """Paralyse uses doses up, so it is refused where it would do nothing."""
        if not self.aims(skill):
            return None
        if foe.own.get(DOSES, 0) < row.params["needs"]:
            return f"{skill.name} needs a foe with {row.params['needs']} doses or more; {foe.name} has fewer"
        return None if may_stop(state, data, foe) else f"{foe.name} can't be stopped again so soon"

    def aims(self, skill: Skill) -> bool:
        return skill.id == "paralyse"

    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        coated = skill.id == "poison_your_weapon" and fight_of(state).own.get(COATED)
        return "your weapon is poisoned already" if coated else None

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        words = self._leave(sim, row, blow) if blow.hits else []
        self._drop(sim, row)
        return words

    def _leave(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        foe, more, words = blow.foe, doing(blow.acts, "dose"), []
        older = blow.skill is not None and blow.skill.id in OLDER
        full = more is not None and foe.own.get(DOSES, 0) >= more.params.get("had", 0)
        n = int(more.params["doses"]) if more is not None and full else int(blow.feeds(row) or older)
        n += fight_of(sim.state).own.get(COATED, 0)
        in_it = foe.own.get(DOSES, 0) + n
        if n and foe.hp:
            words.append(give(sim, foe, n))
        if older:
            words += [give(sim, f, 1) for f in _poisoned_with_it(sim, foe)]
        if doing(blow.acts, "gale") is not None:
            for other in fight_of(sim.state).reachable:
                if (short := in_it - other.own.get(DOSES, 0)) > 0:
                    words.append(give(sim, other, short))
        return words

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
        words, coat, stop = [], doing(acts, "coat"), doing(acts, "paralyse")
        if coat is not None:
            note(sim, COATED, int(coat.params["doses"]), tag="Your weapon is poisoned")
            words.append("There is poison on the character's weapon now.")
        foe = next((f for f in fight_of(sim.state).reachable if f.id == target), None)
        if stop is not None and foe is not None:  # `skill_not_on` has seen that it has the doses.
            turns, left = int(stop.params["exchanges"]), foe.own.get(DOSES, 0) - int(stop.params["doses"])
            note(sim, DOSES, left or None, foe, tag=f"Doses of poison in {foe.name}: {left}")
            words.append(put(sim, foe, HELD, turns, f"{skill.name}: {HELD} ({turns})"))
        if skill.id == SPORES and outcome is not Outcome.FAILURE:
            words += [give(sim, f, 1) for f in fight_of(sim.state).reachable]
        self._drop(sim, row)
        return words

    def _drop(self, sim: Simulation, row: OwnThing) -> None:
        """Every foe whose doses count for as much HP as it has left drops, whatever took the rest."""
        size = foe_hp.hit(sim.state, sim.rules.data)
        for foe in fight_of(sim.state).reachable:
            if not foe.ours and foe.own.get(DOSES, 0) * size * row.params["worth"] >= 100 * foe.hp:
                foe_hp.fell(sim, foe, source=SOURCE, tag="its doses of poison")

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        self._drop(sim, row)
        return []

    def between(self, sim: Simulation, row: OwnThing, found: Found) -> None:
        self._drop(sim, row)

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        """With both paths, whoever attacks someone with poison in them gets some of it."""
        if met(sim.state, sim.rules.data, row.affinity) and fight_of(sim.state).counts.get(VENOM, 0):
            for foe in turn.hitters:
                if foe.hp > 0:
                    give(sim, foe, 1)
        self._drop(sim, row)

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        self._drop(sim, row)
        return []

    def step(self, sim: Simulation, row: OwnThing, foe: Foe | None, start: bool) -> list[str]:
        return [give(sim, foe, 1)] if foe is not None and foe.hp else []

    def holds(self, state: GameState, row: OwnThing) -> bool:
        return on_foes(state, DOSES)

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        more = fight_of(state).own.get(COATED)
        return [f"Poisoned weapon: each good hit leaves {more} more dose"] if more else []

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"doses": foe.own[DOSES]} if foe.own.get(DOSES) else {}


# The Poison in You ------------------------------------------------------------------------------------------


def _carried(state: GameState) -> int:
    return fight_of(state).counts.get(VENOM, 0)


class Venom(Path):
    def refusal(self, state: GameState, data: GameData, row: OwnThing, skill: Skill) -> str | None:
        held = _carried(state)
        if skill.id == "bitter_medicine" and not held:
            return "you carry no poison to make medicine of"
        if skill.id == "drink_poison" and held >= data.counts[VENOM].max:
            return "you carry as much poison as you can"
        return None

    def attack_bonus(self, state: GameState, data: GameData, row: OwnThing) -> int:
        return row.params["attack"] * _carried(state)

    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        gives, held = doing(acts, "pass_on"), _carried(state)
        return [Spend(gives.effect.name, VENOM, held, held)] if gives is not None and held else []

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
        drinks, medicine, held = doing(acts, "drink"), doing(acts, "medicine"), _carried(sim.state)
        if drinks is not None:
            move_stock(sim, row, held + int(drinks.params["gain"]))
        if medicine is None:
            return []
        move_stock(sim, row, 0)
        healed = heal(sim, int(medicine.params["heal"]) * held, skill.name, skill=True)
        return [f"{skill.name} heals {healed} HP."] if healed else []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if held := _carried(sim.state):
            burn(sim, row.params["pay"] * held, row.name)


RULES: dict[str, Path] = {DOSE: Dose(), VENOM: Venom()}


# Skills with a rule of their own ----------------------------------------------------------------------------


class DelayedPoison(Joined):
    def asks(self, skill: Skill) -> tuple[str, ...]:
        return NEXT, AFTER

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or blow.felled:
            return []
        turns = 2 if chosen(sim.state, row.id) == AFTER else 1
        note(sim, row.id, fight_of(sim.state).exchange + turns, blow.foe)
        return [f"The poison in {blow.foe.name} will work {AFTER if turns == 2 else NEXT}."]

    def after_tick(self, sim: Simulation, row: OwnThing, found: Found) -> list[Later]:
        fight, tag = fight_of(sim.state), f"{row.name}: {HELD} (1)"
        due = [f for f in fight.standing if f.own.get(row.id) == fight.exchange + 1]
        return [Later(f, HELD, 1, tag, row.id) for f in due]

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        left = foe.own.get(row.id, 0) - fight_of(state).exchange
        return {"delayed poison": left} if left > 0 else {}


class Acid(Joined):
    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return f"The acid eats through one lock, chain or bar without a sound: {target}."


class SleepDart(Joined):
    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        return (
            f"One person who had not noticed the character sleeps for ten minutes: {target}. Noise or a push "
            "wakes them."
        )


class OfferTheAntidote(Joined):
    """In a fight the offer is kept on the foe, by its exchange; outside one, in the skill's notes."""

    def aims(self, skill: Skill) -> bool:
        return True

    def not_on(self, state: GameState, data: GameData, row: OwnThing, foe: Foe) -> str | None:
        sick = foe.conditions.get(POISONED, 0) > 0 or foe.own.get(DOSES)
        return None if sick else f"{row.name} needs a poisoned foe; {foe.name} isn't"

    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        if (foe := aimed(sim.state, target)) is None:
            return []
        note(sim, row.id, fight_of(sim.state).exchange, foe)
        return [f"{foe.name} is offered the cure. If it gives up, the character cures it."]

    def _open(self, state: GameState, row: OwnThing, check: Check) -> Foe | bool:
        """Whom this roll takes the offer up with: a foe, or True for somebody outside a fight."""
        if state.fight is None:
            asks = check.move == "persuade" or check.category == "persuasion"
            return asks and "waits" in state.skill_notes.get(row.id, {})
        foe = next((f for f in state.fight.foes if f.id == check.target), None)
        if check.move != "settle" or foe is None:
            return False
        return foe if 0 < foe.own.get(row.id, 0) < state.fight.exchange else False

    def check_bonus(self, state: GameState, data: GameData, row: OwnThing, check: Check) -> int:
        return row.params["bonus"] if self._open(state, row, check) else 0

    def rolled(self, sim: Simulation, row: OwnThing, check: Check) -> None:
        taken = self._open(sim.state, row, check)
        if isinstance(taken, Foe):
            note(sim, row.id, None, taken)
        elif taken:
            remember(sim, row, waits=None)

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        kept = state.skill_notes.get(row.id, {})
        if "waits" in kept:
            return f"the cure is still on offer to {kept['waits']}: talk to them first"
        again = kept.get("day") == state.day and kept.get("who") == target.strip().casefold()
        return f"{target} has heard that offer today" if again else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        who = target.strip()
        remember(sim, row, f"{row.name}: {who}", waits=who, who=who.casefold(), day=sim.state.day)
        return (
            f"The cure is on offer to {who}, whom the character poisoned. The next roll to persuade has "
            f"{row.params['bonus']} more chances in 100: make it with them. If they agree, they are cured."
        )

    def lasts(self, state: GameState, row: OwnThing) -> str:
        waits = state.skill_notes.get(row.id, {}).get("waits")
        return f"The cure is on offer to {waits}." if waits else ""

    def foe_marks(self, state: GameState, row: OwnThing, foe: Foe) -> dict[str, int]:
        return {"offered the cure": 1} if foe.own.get(row.id) else {}


class BadReaction(Joined):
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
        there = sum(foe.conditions.get(c, 0) > 0 for c in (BURNING, BLEEDING))
        return [Spend(row.name, "", 0, row.params["hits"] * there)] if there else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """Each thing that was on the foe before the hit reacts."""
        if not blow.hits:
            return []
        p, foe, had, words = row.params, blow.foe, blow.seen.conditions, []
        if BURNING in had:
            for other in [f for f in fight_of(sim.state).reachable if f is not foe]:
                lose(sim, other, p["others"], row.name)
            words.append(f"The poison in {foe.name} catches fire.")
        if BLEEDING in had and foe.hp:
            put(sim, foe, POISONED, effects.FIGHT, f"{row.name}: {POISONED} for the rest of the fight")
            words.append(f"{foe.name} is poisoned for the rest of the fight.")
        if CHILLED in had and foe.hp:
            longer = [
                c for c in (CHILLED, POISONED) if lengthen(sim, foe, c, p["longer"], p["most"], row.name)
            ]
            words += [f"{foe.name} stays {' and '.join(longer)} for longer."] if longer else []
        return words


class PoisonFog(Joined):
    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        """A good hit with a Flame skill, whichever it is, burns the fog."""
        fog = next((e for e in effects.fields(fight_of(sim.state)) if e.effect == f"own_{row.id}"), None)
        if fog is None or not blow.hits or blow.skill is None or "flame" not in blow.skill.affinities:
            return []
        effects.ended(sim, fog)
        for foe in fight_of(sim.state).reachable:
            lose(sim, foe, row.params["hits"], "the burning fog")
        return ["The fog burns, and it is gone."]


class CollectPoison(Joined):
    """`vials` in the skill's notes: what mark each leaves, for how long, and whose it was. `filled`: a vial
    was filled since the last fight won."""

    def _vials(self, state: GameState, row: OwnThing) -> list[dict[str, Any]]:
        return list(state.skill_notes.get(row.id, {}).get("vials", ()))

    def won(self, sim: Simulation, row: OwnThing) -> None:
        remember(sim, row, filled=None)

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        if len(self._vials(state, row)) >= row.params["most"]:
            return f"you hold {row.params['most']} vials already"
        if state.skill_notes.get(row.id, {}).get("filled"):
            return "you have filled a vial since the last fight"
        if rare_story.beaten(state, target) is None:
            today = state.wonders.beaten_day == state.day
            names = [b.name for b in state.wonders.beaten] if today else []
            return f"only a foe you beat in the last fight, today: {names or 'nobody'}"
        return None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        foe = rare_story.beaten(sim.state, target)
        assert foe is not None
        leaves = {**LEAVES, **sim.rules.data.affinities.colours}
        condition, turns = leaves.get(foe.affinity or "", (POISONED, row.params["exchanges"]))
        fresh = {"mark": condition, "turns": turns, "of": foe.name}
        tag = f"{row.name}: a vial from {foe.name} ({condition})"
        remember(sim, row, tag, vials=[*self._vials(sim.state, row), fresh], filled=1)
        return f"One vial is full of what was in {foe.name}. On an attack it leaves a foe {condition}."

    def orders(self, state: GameState, row: OwnThing) -> tuple[str, ...]:
        return tuple(dict.fromkeys(f"{v['mark']} vial" for v in self._vials(state, row)))

    def ordered(self, sim: Simulation, row: OwnThing, choice: str | None) -> list[str]:
        if choice is not None:
            mark(sim, VIAL)
            note(sim, f"{VIAL}_of", choice.removesuffix(" vial"))
        return []

    def _uses(self, sim: Simulation, row: OwnThing) -> dict[str, Any] | None:
        """The vial put on this turn's attack, which is empty now."""
        if not marked(sim.state, VIAL):
            return None
        held, wanted = self._vials(sim.state, row), fight_of(sim.state).own_words[f"{VIAL}_of"]
        used = held.pop(next(n for n, v in enumerate(held) if v["mark"] == wanted))
        note(sim, VIAL, None)
        remember(sim, row, f"{row.name}: the vial from {used['of']} is empty", vials=held or None)
        return used

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        used = self._uses(sim, row)
        if used is None or not blow.hits or not blow.foe.hp:
            return []
        return [
            put(sim, blow.foe, used["mark"], used["turns"], f"{row.name}: {used['mark']} ({used['turns']})")
        ]

    def acted(self, sim: Simulation, row: OwnThing, act: Act) -> list[str]:
        """An attack that was no good hit empties it too; any other move leaves it full."""
        if act.kind == "attack" and self._uses(sim, row) is not None:
            return ["The vial is empty, and it did nothing."]
        return []

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        held = [v["mark"] for v in self._vials(state, row)]
        return [f"Vials: {', '.join(held)}. Any attack can use one"] if held else []

    def lasts(self, state: GameState, row: OwnThing) -> str:
        held = [f"{v['mark']} (from {v['of']})" for v in self._vials(state, row)]
        return f"Vials of poison held: {', '.join(held)}." if held else ""


class ContactPoison(Joined):
    def _words(self, target: str) -> str:
        return next((w for w in ("sleep", "sick") if w in target.casefold()), "")

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        if self._words(target):
            return None
        return "target says the thing, who is meant to touch it, and asleep or sick: 'Rusk's cup, asleep'"

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        until = sim.state.minutes + row.params["day"] + HOUR
        remember(sim, row, f"{row.name}: {target}", thing=target, until=until)
        falls = "asleep" if self._words(target) == "sleep" else "sick"
        return (
            f"The first to touch it within a day falls {falls} for an hour: {target}. If the one named there "
            "is fought in that hour, they start the fight poisoned."
        )

    def _waits(self, state: GameState, row: OwnThing) -> str:
        kept = state.skill_notes.get(row.id, {})
        return kept.get("thing", "") if state.minutes < kept.get("until", 0) else ""

    def started(self, sim: Simulation, row: OwnThing) -> None:
        thing, turns = self._waits(sim.state, row).casefold(), row.params["exchanges"]
        caught = [f for f in fight_of(sim.state).reachable if thing and f.name.casefold() in thing]
        if not caught:
            return
        remember(sim, row, f"{row.name}: {caught[0].name} touched it", thing=None, until=None)
        for foe in caught:
            put(sim, foe, POISONED, turns, f"{row.name}: {POISONED} ({turns})")
            if DOSE in running(sim.state, sim.rules.data):
                give(sim, foe, row.params["doses"])

    def lasts(self, state: GameState, row: OwnThing) -> str:
        thing = self._waits(state, row)
        return f"Poisoned to the touch: {thing}." if thing else ""


class DrawOutPoison(Joined):
    def _kept(self, state: GameState, row: OwnThing) -> str:
        return str(state.skill_notes.get(row.id, {}).get("of", ""))

    def no_use(self, state: GameState, data: GameData, row: OwnThing, target: str) -> str | None:
        held = self._kept(state, row)
        return f"you still hold the poison from {held}" if held else None

    def use(self, sim: Simulation, row: OwnThing, target: str) -> str:
        remember(sim, row, f"{row.name}: from {target}", of=target)
        return f"The poison is out of {target}, and the character keeps it for a foe."

    def after_hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits or not blow.foe.hp or not self._kept(sim.state, row):
            return []
        remember(sim, row, of=None)
        turns = row.params["exchanges"]
        return [put(sim, blow.foe, POISONED, turns, f"{row.name}: {POISONED} ({turns})")]

    def tags(self, state: GameState, data: GameData, row: OwnThing) -> list[str]:
        return ["Poison kept: your next good hit poisons the foe"] if self._kept(state, row) else []

    def lasts(self, state: GameState, row: OwnThing) -> str:
        held = self._kept(state, row)
        return f"The poison from {held} is kept for the next good hit in a fight." if held else ""


class PoisonThorns(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        mark(sim, row.id)
        return []

    def end(self, sim: Simulation, row: OwnThing, turn: Turn) -> None:
        if marked(sim.state, row.id) and DOSE in running(sim.state, sim.rules.data):
            for foe in turn.hitters:
                if foe.hp > 0:
                    give(sim, foe, row.params["doses"])


class KillOrCure(Joined):
    def cast(self, sim: Simulation, row: OwnThing, acts: list[Active], target: str | None) -> list[str]:
        doses = sum(f.own.get(DOSES, 0) for f in fight_of(sim.state).standing)
        percent = min(row.params["most"], row.params["heal"] * doses)
        healed = heal(sim, percent, row.name, skill=True) if percent else 0
        return [f"{row.name} heals {healed} HP."] if healed else []


class BadBlood(Joined):
    def extra_hits(
        self,
        state: GameState,
        data: GameData,
        row: OwnThing,
        foe: Foe,
        skill: Skill | None,
        acts: list[Active],
    ) -> list[Spend]:
        mine = skill is not None and skill.id == row.id
        return [Spend(row.name, "", 0, row.params["hits"])] if mine else []

    def hit(self, sim: Simulation, row: OwnThing, blow: Blow) -> list[str]:
        if not blow.hits:
            return []
        words = [f"It costs the character {burn(sim, row.params['pay'], row.name, price=True)} HP."]
        venom = running(sim.state, sim.rules.data).get(VENOM)
        if venom is not None:
            move_stock(sim, venom, _carried(sim.state) + row.params["gain"])
        return words


SKILLS: dict[str, Path] = {
    "delayed_poison": DelayedPoison(),
    "acid": Acid(),
    "sleep_dart": SleepDart(),
    "offer_the_antidote": OfferTheAntidote(),
    "bad_reaction": BadReaction(),
    "poison_fog": PoisonFog(),
    "collect_poison": CollectPoison(),
    "contact_poison": ContactPoison(),
    "draw_out_poison": DrawOutPoison(),
    "poison_thorns": PoisonThorns(),
    "kill_or_cure": KillOrCure(),
    "bad_blood": BadBlood(),
}
