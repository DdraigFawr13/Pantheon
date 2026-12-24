"""Lessons in towns, and the start with one skill for each affinity (D-214).

On the affinity rules a character begins with one Common skill for each awake affinity, which the player
picks. Every other Common skill of those affinities is taught in each town with a Tallyhouse board, for a
small price and no time. It is the player's own step, with no roll and no turn.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine import affinity, jobs
from pantheon.engine.loot import format_cp
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Skill


def trim_due(state: GameState) -> bool:
    """A character made before D-214 whose story has not begun: only the caller knows that it has not."""
    return state.created and affinity.on(state) and not state.one_start


def trim(sim: Simulation) -> None:
    """Such a character starts by the new rule: the free everyday skills go, and the picks stay."""
    kits = {i for a in sim.state.affinities for i in sim.rules.data.affinity_kits.get(a, ())}
    gone = [s for s in sim.state.skills if s in kits]
    sim.emit("start_trimmed", {"skills": gone, "affinities": sorted(sim.state.affinities)})


def first_pick(state: GameState, data: GameData) -> str | None:
    """The affinity whose one starting pick is the next offer; None for any other offer (a joined skill)."""
    if not state.one_start or not state.skill_offers:
        return None
    skills = {s.id: s for s in data.skills}
    of = {skills[s].affinity for s in state.skill_offers[0] if s in skills}
    name = next(iter(of)) if len(of) == 1 else None
    held = {skills[s].affinity for s in state.skills if s in skills}
    return name if name in state.affinities and name not in held else None


def price(data: GameData, skill: Skill) -> int:
    """What a lesson costs, in copper: less for the everyday magic that wins no fights."""
    terms = data.affinity_rules.lessons
    return terms.everyday_cp if skill.id in data.everyday_magic() else terms.price_cp


def taught(state: GameState, data: GameData) -> dict[str, list[Skill]]:
    """The skills a town would teach this character now, by the awake affinity that opens each: the strongest,
    where two do. Cheapest first, then by name."""
    awake = sorted(state.affinities, key=lambda a: (-affinity.learning_value(state, data, a), a))
    found: dict[str, list[Skill]] = {a: [] for a in awake}
    waiting = {s for offer in state.skill_offers for s in offer}
    for skill in data.skills_on(True):
        if skill.rarity != "common" or skill.tier > max(1, state.tier):
            continue
        if skill.id in state.skills or skill.id in waiting:
            continue
        by = next((a for a in awake if a in affinity.gating(data, skill)), None)
        if by is not None and affinity.learn_refusal(state, data, skill, "common") is None:
            found[by].append(skill)
    return {a: sorted(row, key=lambda s: (price(data, s), s.name)) for a, row in found.items() if row}


def refusal(state: GameState, data: GameData) -> str:
    """Why no lesson can be had here and now, or ""."""
    if not affinity.on(state):
        return "town lessons are for the affinity rules"
    if state.fight is not None:
        return "nobody takes a lesson in a fight"
    if state.rift is not None:
        return "nobody teaches inside a rift"
    if jobs.town_of(state, data) is None:
        return f"lessons are taught in towns: {', '.join(towns(data))}"
    return ""


def towns(data: GameData) -> list[str]:
    """The names of the towns that teach."""
    ids = data.jobs.towns if data.jobs is not None else ()
    return [p.name for i in ids if (p := data.regions.place_of(i)) is not None]


def learn(sim: Simulation, wanted: str) -> dict[str, Any]:
    """Pay for one lesson, by the skill's id or name, and know the skill at rank 1."""
    state, data = sim.state, sim.rules.data
    if why := refusal(state, data):
        raise Rejected(why)
    rows = [s for row in taught(state, data).values() for s in row]
    words = wanted.strip().lower()
    skill = next((s for s in rows if words in (s.id, s.name.lower())), None)
    if skill is None:
        held = next(
            (s for s in data.skills if words in (s.id, s.name.lower()) and s.id in state.skills), None
        )
        if held is not None:
            raise Rejected(f"the character knows {held.name} already")
        names = ", ".join(s.name for s in rows) or "nothing more"
        raise Rejected(f"no town teaches this character {wanted}; they could learn: {names}")
    cost = price(data, skill)
    if state.purse_cp < cost:
        raise Rejected(
            f"a lesson in {skill.name} costs {format_cp(cost)}; the character has {format_cp(state.purse_cp)}"
        )
    town = data.regions.place_of(jobs.town_of(state, data) or "")
    sim.emit("currency_changed", {"delta_cp": -cost, "reason": f"a lesson in {skill.name}"})
    sim.emit(
        "skill_gained",
        {"skill": skill.id, "rank": 1, "rarity": "common", "town": town.name if town else "town"},
    )
    return {"skill": skill.id, "paid": format_cp(cost), "purse": format_cp(state.purse_cp)}


def lines(state: GameState, data: GameData) -> list[str]:
    """What the narrator is told in a town that teaches; the page holds the list itself."""
    if refusal(state, data) or not (rows := taught(state, data)):
        return []
    terms, names = data.affinity_rules.lessons, ", ".join(data.affinities.label(a) for a in rows)
    return [
        f"Lessons in this town: every Common skill of {names}, {format_cp(terms.price_cp)} each, everyday "
        f"magic {format_cp(terms.everyday_cp)}. When the character pays someone here to teach one, "
        "learn_in_town with its name; it takes the coin itself."
    ]
