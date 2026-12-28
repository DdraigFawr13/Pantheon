"""Rarer abilities: Epic and Legendary skills found in play, each with a rule of its own (MF4, D-208).

They live in `world/data/rare_skills.yaml`, apart from every other skill, so nothing that teaches, draws or
sells a skill can reach one. This module finds and learns them, keeps which are ready, and counts their
limits. `engine/rare_use.py` holds the one call that uses one and the table of what each does; the modules in
that table read this one and never the other way round.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from pantheon.engine import affinity, foe_hp
from pantheon.engine.state import Foe, GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, RareSkill, RareSkills

DECLINE = "decline"
PASSED_TURNS = 20  # How long one that was not picked stays away: most of a sitting (D-266).
TITLE = "A rarer ability: one of these, or none"


class RareUse(BaseModel):
    """What one use of a rarer ability takes. Each skill reads only what its rule needs."""

    model_config = ConfigDict(extra="ignore")

    skill: str = Field(description="The id of a rarer ability that is ready.")
    target: str = Field(default="", description="A foe's id, a person, a place or a thing, as it needs.")
    other: str = Field(default="", description="A second one, if its rule names two.")
    foes: list[str] = Field(default_factory=list, description="Several foes' ids, if you choose some.")
    choice: str = Field(default="", description="One of the choices its rule names.")
    words: str = Field(default="", description="The player's own words, if its rule asks for some.")


@dataclass(frozen=True)
class Handler:
    """What one rarer ability does.

    `use(sim, args)` does it and returns {"summary": words for the narrator}, plus, for one that takes the
    whole move in a fight, "block" (percent of the foes' blows it stops) or "ended": "fled". It may raise
    Rejected at any point: the shared call undoes all it did. `goes_on(state, args)` is true when this call
    only carries on an earlier use: that costs no use, and works though the skill is no longer ready."""

    use: Callable[[Simulation, RareUse], dict[str, Any]]
    goes_on: Callable[[GameState, RareUse], bool] | None = None


# Rows -------------------------------------------------------------------------------------------------------


def rules(data: GameData) -> RareSkills | None:
    return data.rare_skills


def row(data: GameData, skill_id: str) -> RareSkill | None:
    """The ability with this id, or None. One not built yet is still found here; `fits` leaves it out."""
    found = data.rare_skills
    return next((s for s in found.skills if s.id == skill_id), None) if found is not None else None


def params(data: GameData, skill_id: str) -> Mapping[str, int | str]:
    found = row(data, skill_id)
    return found.params if found is not None else {}


# Finding and learning ---------------------------------------------------------------------------------------


def fits(state: GameState, data: GameData, rarity: str) -> list[RareSkill]:
    """The live abilities of a rarity this character could learn now: on the affinity rules, with an awake
    affinity it names (any, if it names none) at the gate. Being fated is never asked (D-206)."""
    found = data.rare_skills
    if found is None or not affinity.on(state):
        return []
    gate = found.gates.of(rarity)
    values = {a: affinity.learning_value(state, data, a) for a in affinity.awake(state)}
    strong = {a for a, value in values.items() if value >= gate}
    return [
        s
        for s in found.skills
        if s.live
        and s.rarity == rarity
        and s.id not in state.rare_known
        and (strong & set(s.affinities) if s.affinities else strong)
    ]


def rests(state: GameState, skill_id: str, turn: int) -> bool:
    """Whether this one was on offer a short while ago and not picked, so it doesn't come back yet."""
    passed = state.rare_passed.get(skill_id)
    return passed is not None and turn - passed < PASSED_TURNS


def find(sim: Simulation, source: Literal["elite", "core", "small_core"]) -> None:
    """A moment that may turn an Epic up by luck: `elite`, `core` or `small_core`. Nothing is rolled when
    nothing fits, or while an earlier find still waits for the player's choice. Deeds earn Epics too, and only
    a hunt leads to a Legendary (`engine/rare_finds.py`)."""
    state, data = sim.state, sim.rules.data
    if data.rare_skills is None or state.rare_offer:
        return
    options = [s for s in fits(state, data, "epic") if not rests(state, s.id, sim.turn)]
    if options and sim.rng.roll("rare", 100) <= data.rare_skills.finds[source]:
        offer(sim, options, source)


def offer(sim: Simulation, options: list[RareSkill], source: str, sure: str = "") -> None:
    """Offer a choice of up to three of these; the one called `sure` is always among them."""
    found = sim.rules.data.rare_skills
    assert found is not None
    if len(options) > found.offer:
        others = tuple(s.id for s in options if s.id != sure)
        picked = sim.rng.choose_distinct("rare", others, found.offer - bool(sure))
        options = [s for s in options if s.id in (sure, *picked)]
    sim.emit(
        "rare_offered",
        {"skills": [s.id for s in options], "source": source, **({"earned": sure} if sure else {})},
    )


def beaten(sim: Simulation) -> None:
    """Each elite beaten in the fight just won, felled or talked down. One a companion's presence added
    counts for nothing (D-170)."""
    fight = sim.state.fight
    for foe in fight.foes if fight is not None else []:
        if foe.worth == "elite" and foe.hp <= 0 and not foe.for_nothing:
            find(sim, "elite")


def choose(sim: Simulation, choice: str) -> None:
    """The player's pick from an offer, or none of it."""
    state = sim.state
    if not state.rare_offer:
        raise Rejected("no rarer ability is on offer")
    if choice == DECLINE:
        sim.emit("rare_declined", {"skills": list(state.rare_offer), "turn": sim.turn})
        return
    if choice not in state.rare_offer:
        raise Rejected(f"choose one of: {', '.join([*state.rare_offer, DECLINE])}")
    learn(sim, choice)


def learn(sim: Simulation, skill_id: str) -> None:
    """Learn one; it is ready at once if there is room for it."""
    state, data = sim.state, sim.rules.data
    found = row(data, skill_id)
    if found is None or not found.live:
        raise Rejected(f"there is no rarer ability {skill_id}")
    if skill_id in state.rare_known:
        raise Rejected(f"{found.name} is known already")
    room = len(ready_of(state, data, found.rarity)) < slots(state, data, found.rarity)
    sim.emit(
        "rare_learned",
        {"skill": skill_id, "name": found.name, "rarity": found.rarity, "ready": room, "turn": sim.turn},
    )


# Ready ------------------------------------------------------------------------------------------------------


def slots(state: GameState, data: GameData, rarity: str) -> int:
    """How many of a rarity may be ready at once: one Epic for each tier, one Legendary."""
    if data.rare_skills is None:
        return 0
    held = data.rare_skills.slots
    return held.epic_per_tier * max(1, state.tier) if rarity == "epic" else held.legendary


def ready_of(state: GameState, data: GameData, rarity: str) -> list[str]:
    """The ready ones of a rarity, the longest ready first."""
    return [i for i in state.rare_ready if (r := row(data, i)) is not None and r.rarity == rarity]


def rested(sim: Simulation) -> None:
    """A full rest is over: until the next fight or the next day `state.rare_swap` is true, and the player
    may change which are ready."""
    if sim.state.rare_known and not sim.state.rare_swap:
        sim.emit("rare_swap_opened", {"spare": bool(can_ready(sim.state))})


def can_ready(state: GameState) -> list[str]:
    """What is known and not ready."""
    return [i for i in state.rare_known if i not in state.rare_ready]


def make_ready(sim: Simulation, wanted: str) -> None:
    """The player readies one, by id or name. With no room left, the one longest ready makes way."""
    state, data = sim.state, sim.rules.data
    names = {n.lower(): r for i in state.rare_known if (r := row(data, i)) for n in (r.id, r.name)}
    found = names.get(wanted.strip().lower())
    if found is None:
        known = ", ".join(r.name for i in state.rare_known if (r := row(data, i))) or "none yet"
        raise Rejected(f"no such rarer ability; the character knows {known}")
    if found.id in state.rare_ready:
        raise Rejected(f"{found.name} is ready already")
    held = ready_of(state, data, found.rarity)
    out = held[0] if len(held) >= slots(state, data, found.rarity) else None
    if out is not None and not state.rare_swap:
        raise Rejected("which are ready is changed after a full rest, before the next fight or the next day")
    put = row(data, out) if out is not None else None
    sim.emit(
        "rare_readied",
        {"skill": found.id, "name": found.name, **({"out": put.id, "out_name": put.name} if put else {})},
    )


# Limits -----------------------------------------------------------------------------------------------------


def wait(state: GameState, skill: RareSkill) -> str:
    """When a spent one can be used again ("tomorrow", "in 3 days", "after a full rest"), or "" for now."""
    in_fight = state.fight.rare_used.get(skill.id, 0) if state.fight is not None else 0
    if skill.per_fight is not None and in_fight >= skill.per_fight:
        return "in the next fight"
    if skill.per_rest is not None and state.rare_uses.get(skill.id, 0) >= skill.per_rest:
        return "after a full rest"
    if skill.every_days is not None and skill.id in state.rare_spent:
        left = state.rare_spent[skill.id] + skill.every_days - state.day
        if left > 0:
            return "tomorrow" if left == 1 else f"in {left} days"
    return ""


def refusal(state: GameState, data: GameData, skill: RareSkill) -> str | None:
    """Why this ability cannot be used now, or None. Its own handler may still refuse."""
    if skill.id not in state.rare_known:
        return f"the character does not know {skill.name}"
    if skill.id not in state.rare_ready:
        return f"{skill.name} is not ready; the player may ready it after a full rest"
    if state.sworn_off and state.sworn_off in skill.affinities:
        return f"the character swore off {data.affinities.label(state.sworn_off)}"
    if left := wait(state, skill):
        return f"{skill.name} has been used; it can be used again {left}"
    return None


def status(state: GameState, skill: RareSkill) -> str:
    """How it stands, in the player's words."""
    if skill.id not in state.rare_ready:
        return "Not ready"
    if left := wait(state, skill):
        return f"Used: ready again {left}"
    if skill.per_rest is not None:
        return f"Ready: {skill.per_rest - state.rare_uses.get(skill.id, 0)} left"
    return "Ready"


# For the modules in the table -------------------------------------------------------------------------------


def note(sim: Simulation, skill_id: str, values: Mapping[str, Any], tag: str = "") -> None:
    """Keep something of an ability's own beyond the fight, in `state.rare_notes[skill_id]`. None takes a key
    off. `tag` is the Ledger's line."""
    sim.emit("rare_noted", {"skill": skill_id, "set": dict(values), **({"tag": tag} if tag else {})})


def notes(state: GameState, skill_id: str) -> dict[str, Any]:
    return state.rare_notes.get(skill_id, {})


def mark(sim: Simulation, marks: Mapping[str, int], tag: str = "") -> None:
    """Keep numbers for the fight, in `fight.rare`; 0 takes one off. Start each key with the skill's id."""
    sim.emit("rare_marked", {"set": dict(marks), **({"tag": tag} if tag else {})})


def hit(sim: Simulation, foe: Foe, hits: int, skill: RareSkill, size: int | None = None) -> int:
    """Hits that nothing turns, the character's or of a `size`. Returns the HP they took."""
    return foe_hp.land(sim, foe, hits, size, source="rare", tag=skill.name).damage


def taken(foe: Foe, lost: int) -> str:
    """ "The wolf loses 40 HP and falls", for a summary."""
    hurt = f"{foe.name} loses {lost} HP"
    return f"{hurt} and falls" if foe.hp <= 0 else f"{hurt}, {foe.hp} left"
