"""What the Ledger points at, once each (MF20.S6, D-266): something the character carries that would help and
lies unused, the teachers in towns, and that a night in this rift would give no rest (MF20.S7).

- A charm: after a roll of its kind that was made without it.
- A better weapon or armour than the one in use: a turn or more after it came.
- A rare part: as soon as the character's trade could use it where they stand, with what they hold.
- The night: inside a rift, once HP or a pool is under half or something waits for a full rest, once a rift.
- The teachers: when somebody in a town speaks of them. The narrator is asked for that (`lines`), and after
  `ASKS` scenes in a town without it the Ledger says it alone.

One pointer a turn, and none in danger. The one state kept is `GameState.pointed`, the ids of what was pointed
at (`TEACHERS` for the last, `NIGHT` and the rift's id for a night), and `teachers_unsaid`.
"""

from __future__ import annotations

import re
from typing import Any

from pantheon.engine import (
    affinity,
    equipment,
    gear,
    improve,
    jobs,
    lessons,
    limits,
    professions,
    quiet,
    rifts,
)
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData, Item

TEACHERS = "teachers"
NIGHT = "night:"
ASKS = 3
_SAID = re.compile(r"\b(?:teach(?:es|ers?|ing)?|taught|lessons?|tutors?)\b", re.IGNORECASE)


def _calm(state: GameState) -> bool:
    return state.offer_resolved and not (state.dead or state.retired or quiet.danger(state))


def _unheard(state: GameState, data: GameData) -> bool:
    """Whether the character could take lessons, here or in a town, and has not heard of the teachers."""
    if TEACHERS in state.pointed or not affinity.on(state) or not _calm(state) or state.rift is not None:
        return False
    return bool(lessons.taught(state, data))


def lines(state: GameState, data: GameData, turn: int | None) -> list[str]:
    """Asks the narrator to let somebody speak of the teachers, from the turn after the opening. A scene that
    only now comes to a town is asked beforehand, since the way there is recorded after the prose."""
    if turn is None or turn < 2 or not _unheard(state, data):
        return []
    where = "If somebody from the town is in this scene, let them"
    if jobs.town_of(state, data) is None:
        towns = ", ".join(lessons.towns(data))
        where = f"If this scene comes to one of these towns ({towns}), let somebody there"
    return [
        f"The character has not heard yet that towns have teachers. {where} mention once, in passing and in "
        "their own way, that people here teach magic for a little coin (use the word teach, teacher or "
        "lesson). It is news, not an errand: nobody presses it."
    ]


def settle(sim: Simulation, scene: str) -> None:
    """At the end of a story turn, whose prose is `scene` (empty when the engine wrote it)."""
    if not _calm(sim.state):
        return
    hears = _unheard(sim.state, sim.rules.data) and jobs.town_of(sim.state, sim.rules.data) is not None
    if hears and _SAID.search(scene):
        return _teachers(sim)
    came = {p["item"] for t, p in sim.events if t == "item_changed" and p["quantity"] > 0}
    found = _night(sim) or _charm(sim, came) or _better(sim, came) or _part(sim, came)
    if found:
        sim.emit("pointed_out", found)
    if not hears or sim.turn < 2:  # The narrator is not asked in the opening.
        return
    if sim.state.teachers_unsaid + 1 < ASKS:
        sim.emit("teachers_unsaid", {"scenes": sim.state.teachers_unsaid + 1})
    elif not found:
        _teachers(sim)


def _night(sim: Simulation) -> dict[str, Any]:
    """The rift the character is in, once a full rest is something they would look for."""
    state, here = sim.state, rifts.current(sim.state, sim.rules.data)
    if here is None or NIGHT + here[0].id in state.pointed:
        return {}
    pools = ((state.hp, state.max_hp), (state.mana, state.max_mana), (state.stamina, state.max_stamina))
    waits = state.rare_uses or state.strains or state.exhausted or limits.burnt(state)
    if not waits and all(2 * left >= most for left, most in pools):
        return {}
    return {"kind": "night", "item": NIGHT + here[0].id, "called": here[0].name}


def _teachers(sim: Simulation) -> None:
    state, data = sim.state, sim.rules.data
    prices = [lessons.price(data, s) for row in lessons.taught(state, data).values() for s in row]
    told = {"skills": len(prices), "from_cp": min(prices), "to_cp": max(prices)}
    sim.emit("pointed_out", {"kind": TEACHERS, "item": TEACHERS, **told})


def _unused(state: GameState, data: GameData, came: set[str]) -> list[Item]:
    """What is carried, was not pointed at and did not come in this very turn, whose own line says it."""
    told = {*state.pointed, *came, *state.equipped.values()}
    return [i for k in state.inventory if k not in told and (i := data.item_of(k)) is not None]


def _charm(sim: Simulation, came: set[str]) -> dict[str, Any]:
    """A charm that would have counted on a roll of this turn, which had none."""
    state, data = sim.state, sim.rules.data
    rolled = {p.get("category") for t, p in sim.events if t == "check_resolved" and not p.get("automatic")}
    worn = data.item_of(state.equipped.get("charm", ""))
    if worn is not None:
        rolled.discard(worn.check)
    fits = [i for i in _unused(state, data, came) if i.kind == "charm" and i.check in rolled]
    if not fits:
        return {}
    best = max(fits, key=lambda i: i.check_bonus + equipment.bonus(data, i, equipment.copy_at(state, i.id)))
    return {
        "kind": "charm",
        "item": best.id,
        "called": gear.called(state, best),
        "check": best.check,
        "bonus": best.check_bonus + equipment.bonus(data, best, equipment.copy_at(state, best.id)),
        "in_use": gear.called(state, worn) if worn is not None else None,
    }


def _better(sim: Simulation, came: set[str]) -> dict[str, Any]:
    """A weapon or armour in the pack that does more than the one in use."""
    state, data = sim.state, sim.rules.data
    for kind in ("weapon", "armour"):
        if kind == "armour" and gear.no_armour(state, data):
            continue
        worn = data.item_of(state.equipped.get(kind, ""))
        now = gear.number(state, data, worn) if worn is not None else 0
        if kind == "weapon" and state.conjured:
            from pantheon.engine import foe_hp

            now = foe_hp.weapon(state, data)
        held = [i for i in _unused(state, data, came) if i.kind == kind]
        best = max(held, key=lambda i: gear.number(state, data, i), default=None)
        if best is not None and gear.number(state, data, best) > now:
            said = {"kind": "gear", "item": best.id, "called": gear.called(state, best)}
            return {**said, **gear.beside(state, data, best)}
    return {}


def _part(sim: Simulation, came: set[str]) -> dict[str, Any]:
    """The rare part, when an improvement could be made here and now."""
    state, data = sim.state, sim.rules.data
    terms, held = data.crafts.improve, {i.id for i in _unused(state, data, came)}
    if terms is None or state.rift is not None or terms.part not in held:
        return {}
    can = []
    for improve_id, kind in improve.KINDS.items():
        if kind not in gear.by_part(state, data):
            continue
        try:
            recipe = improve.recipe(state, data, improve_id)
        except Rejected:  # Nothing better is left to make of this kind.
            continue
        if not professions.cannot_get(state, data, recipe, state.purse_cp):
            can.append((kind, recipe))
    if not can:
        return {}
    kinds = {kind for kind, _ in can}
    recipe = can[0][1]  # Each kind's step is of the character's Tier, so all take the same.
    return {
        "kind": "part",
        "item": terms.part,
        "improves": [vars(o) for o in gear.offers(state, data) if o.kind in kinds],
        "salvage": recipe.inputs[terms.salvage],
        "buy": professions.lacking(state, data, recipe).get(terms.salvage, 0),
        "buy_cp": professions.material_cost(data, professions.lacking(state, data, recipe)),
        "hours": recipe.hours,
    }
