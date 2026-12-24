"""Player commands: choices that go from the UI to the engine with no narrator (architecture section 6)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from pantheon.engine import affinity, fate, rival, talents
from pantheon.engine.progression import (
    offer_missed_picks,
    offer_skills,
    offer_taught_skill,
    open_class_affinity,
    second_offer_key,
)
from pantheon.engine.state import STATS, debt_hook
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.traits import needs_attunement, trait_of


class CharacterChoices(BaseModel):
    name: str
    people: str
    origin: str
    age: int
    flaw: str
    debt: str
    stats: dict[str, int]
    people_stat: str | None = None
    innate_affinity: str | None = None  # An option of the people, or "random" (D-150).
    unwritten: bool = False  # Close the Ledger at the Awakening: the harder road (D-119).
    ruleset: Literal["classes", "affinity"] = "classes"  # The affinity ruleset is experimental (D-136).
    second_affinity: str | None = None  # On that ruleset, a rare one the player chose to wake (MP.S2, D-180).
    rite: Literal["usual", "wild"] = "usual"  # On that ruleset: a wild one wakes 3 or 4, all rolled (D-194).
    fate: Literal["ordinary", "fated"] = "ordinary"  # On that ruleset: better odds, with a floor (D-206).


SIGN = "Sign: at the rite the Ledger marked one line twice, and someone there noticed"  # Fated (D-206).
RANDOM = "random"  # An innate affinity choice that the engine rolls from the people's options (D-150).


def innate_affinity_options(sim: Simulation, people_id: str) -> tuple[str, ...]:
    data = sim.rules.data
    people = next((p for p in data.peoples if p.id == people_id), None)
    if people is None:
        raise Rejected(f"unknown people: {people_id}")
    if people.innate_affinity[0] in ("any_basic", "birth_rift"):
        return data.affinities.basic
    return people.innate_affinity


def create_character(sim: Simulation, choices: CharacterChoices) -> None:
    """Build the character from `world/protagonist_seed.md` and offer the two drawn gods' Oaths."""
    data = sim.rules.data
    if sim.state.created:
        raise Rejected("the character already exists")
    if not choices.name.strip():
        raise Rejected("a character needs a name")
    on_affinity = affinity.named(choices.ruleset)
    if on_affinity and choices.unwritten:
        raise Rejected("the affinity ruleset has no Unwritten road yet")
    second = choices.second_affinity
    if second is not None and not on_affinity:
        raise Rejected("a second affinity is chosen only on the affinity ruleset")
    if second is not None and second not in data.affinity_rules.choosable_second:
        offered = ", ".join(data.affinity_rules.choosable_second)
        raise Rejected(f"the second affinity is rolled, or one of: {offered}")
    wild = choices.rite == "wild"
    if wild and not on_affinity:
        raise Rejected("a wild rite is held only on the affinity ruleset")
    fated = choices.fate == "fated"
    if fated and not on_affinity:
        raise Rejected("a fated start is only for the affinity ruleset")
    if on_affinity and sim.state.opening_gods:
        raise Rejected("a timeline from before D-059 keeps the class rules")
    if not 16 <= choices.age <= 30:
        raise Rejected("age must be 16 to 30")
    if set(choices.stats) != set(STATS) or sorted(choices.stats.values()) != sorted(data.origins.stat_array):
        raise Rejected(f"stats must assign {list(data.origins.stat_array)} across {list(STATS)}")
    options = innate_affinity_options(sim, choices.people)
    people = next(p for p in data.peoples if p.id == choices.people)
    origin = next((o for o in data.origins.origins if o.id == choices.origin), None)
    if origin is None:
        raise Rejected(f"unknown origin: {choices.origin}")
    people_stat = choices.people_stat if people.stat == "any" else people.stat
    if people_stat not in STATS:
        raise Rejected(f"{people.name} choose one stat for their +3")
    innate = choices.innate_affinity or (options[0] if len(options) == 1 else RANDOM if wild else None)
    if wild and (second is not None or (innate != RANDOM and len(options) > 1)):
        raise Rejected("a wild rite rolls every affinity: choose neither the innate one nor the second")
    if innate == RANDOM:  # The player leaves it to the dice: one of the people's options (D-150).
        innate = options[sim.rng.roll("world", len(options)) - 1]
    if innate not in options:
        raise Rejected(f"innate affinity must be one of {list(options)} or {RANDOM}")

    stats = dict(choices.stats)
    stats[people_stat] += 3
    stats[origin.stat] += 2
    sim.emit(
        "character_created",
        {
            "name": choices.name.strip(),
            "people": people.id,
            "origin": origin.id,
            "age": choices.age,
            "flaw": choices.flaw,
            "debt": choices.debt,
            "coin": data.origins.start_coin_silver,
            "stats": stats,
            "affinities": {} if on_affinity else {innate: 1},
            "skills": {origin.skill: 1},
            "standing": dict(origin.standing),
            "keepsakes": list(origin.keepsakes),
            **({"ruleset": choices.ruleset} if on_affinity else {}),
            **({"fated": True} if fated else {}),
        },
    )
    if sim.state.opening_gods:
        if choices.unwritten:
            raise Rejected("a timeline from before D-059 stays Unwritten by refusing both Oaths")
    elif choices.unwritten:  # The Ledger opens and the character closes it (D-119).
        sim.emit("flag_set", {"key": "unwritten_path", "value": True, "reason": "closed the Ledger"})
    else:  # The Ledger opens at creation; Oaths are earned later (D-059).
        sim.emit("awakened", {"level": 1})
    if fated:
        fate.start(sim, lambda s: _hold_rite(s, innate, second, wild))
    elif on_affinity:
        _hold_rite(sim, innate, second, wild)
    for item_id, count in origin.kit.items():  # The Origin kit (G-25); its first weapon is in hand (D-065).
        sim.emit("item_changed", {"item": item_id, "quantity": count, "reason": "Origin kit"})
        item = data.item_of(item_id)
        if item is not None and item.equippable and item.kind not in sim.state.equipped:
            sim.emit("item_equipped", {"slot": item.kind, "item": item.id})
    threads = [debt_hook(choices.debt), f"Complication: {origin.complication}", *([SIGN] if fated else [])]
    for description in threads:
        sim.emit(
            "hook_registered",
            {
                "id": len(sim.state.hooks) + 1,
                "turn": sim.turn,
                "description": description,
                "due_condition": "when the story has room for it",
                "source_choice": "character creation",
            },
        )
    gods = {g.id: g for g in data.gods}
    for god_id in sim.state.opening_gods:  # Only a timeline made before D-059 drew opening gods.
        sim.emit("oath_offered", {"god": god_id, "oath": gods[god_id].first_oath})
    if choices.unwritten:  # A Common skill of the people's affinity, from a teacher (D-119).
        offer_taught_skill(sim, innate)
    if not sim.state.opening_gods:  # A timeline from before D-059 keeps its old order.
        talents.ensure_talent_offer(sim)  # The Talent is the first pick, before class (D-080 (17)).


def _hold_rite(sim: Simulation, innate: str, second: str | None, wild: bool) -> tuple[str, ...]:
    """The rite, then one Common pick for each awake affinity (MA.S1). Returns the rite's extra affinities."""
    rules = sim.rules.data.affinity_rules
    extras = affinity.rite(sim, innate, second, wild)
    for element in sorted(sim.state.affinities, key=lambda a: (a != innate, a)):
        offer_taught_skill(sim, element)
    for element in sorted(sim.state.affinities):  # That pick held the new skills already (MP.S3).
        if element in rules.style_offer:
            sim.emit("style_offered", {"affinity": element})
        if element in rules.second_offer:
            sim.emit("style_offered", {"affinity": second_offer_key(element)})
    return extras


def choose_class(sim: Simulation, class_id: str) -> None:
    if not sim.state.needs_class:
        raise Rejected("no class choice is due")
    if class_id not in {c.id for c in sim.rules.data.classes}:
        raise Rejected(f"unknown class: {class_id}")
    sim.emit("class_chosen", {"class_id": class_id})
    open_class_affinity(sim)
    offer_skills(sim)
    if sim.state.class_from is not None:  # A late awakening: its class's offer comes at once (D-119).
        offer_missed_picks(sim)


def choose_profession(sim: Simulation, profession: str) -> None:
    if not sim.state.needs_profession:
        raise Rejected("no profession choice is due")
    if profession not in sim.rules.data.professions.all():
        raise Rejected(f"unknown profession: {profession}")
    sim.emit("profession_chosen", {"profession": profession})
    rival.introduce(sim)  # The other survivor of the fall steps forward (D-124).


def choose_attunement(sim: Simulation, element: str) -> None:
    """Attuned (D-045): the Elementalist picks the element its spells favour, once."""
    trait = trait_of(sim.state, sim.rules.data)
    if trait is None or not needs_attunement(sim.state, sim.rules.data):
        raise Rejected("no attunement choice is due")
    if element not in trait.attunements:
        raise Rejected(f"attune to one of: {', '.join(trait.attunements)}")
    sim.emit("attuned", {"element": element})
    if not sim.state.affinities.get(element):  # Attuning opens the element's affinity (G-36, D-063).
        sim.emit("affinity_raised", {"affinity": element, "rank": 1})
    offer_missed_picks(sim)  # The Level 1 spell its class could not offer before the element (D-080 (13)).


def allocate_point(sim: Simulation, stat: str) -> None:
    if sim.state.free_points < 1:
        raise Rejected("no free points to place")
    if stat not in STATS:
        raise Rejected(f"unknown stat: {stat}")
    sim.emit("stat_point_allocated", {"stat": stat})
