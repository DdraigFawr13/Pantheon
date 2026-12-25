"""Better gear that turns up as a character grows (MF9.S2b, D-222, D-230; docs/specs/growth.md "The list").

Two ladders, weapons and armour, in `rewards.yaml` `gear`. A step is due three levels after the last one; the
next elite beaten or settled, rift floor cleared or bounty paid then finds it. The item goes in the pack: only
the player puts it on. The one state kept is `GameState.gear_step`, the level of the last step.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.oaths import boon_growth
from pantheon.engine.state import Fight, Foe, GameState, settled_before
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import trait_of
from pantheon.world.schemas import GameData, Item


def number(state: GameState, data: GameData, item: Item) -> int:
    """What an item is measured by on its ladder: a weapon's damage, armour's block, with an Oath's growth."""
    return (item.damage if item.kind == "weapon" else item.block_percent) + boon_growth(state, data, item.id)


def _ladder(data: GameData, kind: str) -> list[Item]:
    terms = data.rewards.gear
    ids = (terms.weapons if kind == "weapon" else terms.armour) if terms is not None else ()
    return [item for i in ids if (item := data.item_of(i)) is not None]


def _place(state: GameState, data: GameData, kind: str) -> int:
    """How many steps the best item owned equals or beats, also one that is no step itself."""
    owned = (data.item_of(i) for i in state.inventory)
    best = max((number(state, data, i) for i in owned if i is not None and i.kind == kind), default=0)
    return _steps_met(data, kind, best)


def _steps_met(data: GameData, kind: str, best: int) -> int:
    return sum(1 for s in _ladder(data, kind) if (s.damage or s.block_percent) <= best)


def _no_armour(state: GameState, data: GameData) -> bool:
    """Whether wearing armour would cost the character something: weapons come first then."""
    terms, trait = data.rewards.gear, trait_of(state, data)
    skills = terms.no_armour_skills if terms is not None else ()
    return (trait is not None and bool(trait.defence_stats)) or any(s in state.skills for s in skills)


def _above(state: GameState, data: GameData, kind: str) -> Item | None:
    """The step after the character's place, never below their tier's first and never above their tier."""
    ladder, tier = _ladder(data, kind), max(1, state.tier)
    first = next((n for n, s in enumerate(ladder) if s.tier == tier), len(ladder))
    at = max(_place(state, data, kind), first)
    return ladder[at] if at < len(ladder) and ladder[at].tier <= tier else None


def next_step(state: GameState, data: GameData) -> Item | None:
    """What a due step pays: the ladder where the character stands lower, a tie to armour, else the other."""
    weapon_first = _no_armour(state, data) or _place(state, data, "weapon") < _place(state, data, "armour")
    order = ("weapon", "armour") if weapon_first else ("armour", "weapon")
    return next((s for kind in order if (s := _above(state, data, kind)) is not None), None)


def due(state: GameState, data: GameData) -> bool:
    terms = data.rewards.gear
    if terms is None or state.dead:
        return False
    if state.gear_step is None:  # Also a save from before this rule: one is due at once.
        return state.steps >= terms.first_level
    return state.steps - state.gear_step >= terms.every_levels


def find(sim: Simulation, source: str) -> dict[str, Any]:
    """Pay the step that is due, if any. Returns it for a tool's result, so the narrator can tell of it."""
    state, data = sim.state, sim.rules.data
    item = next_step(state, data) if due(state, data) else None
    if item is None:
        return {}
    worn = data.item_of(state.equipped.get(item.kind, ""))
    sim.emit(
        "item_changed",
        {
            "item": item.id,
            "quantity": 1,
            "reason": source,
            "step": state.steps,
            "gives": gives(state, data, item),
            "in_use": {"item": worn.id, "gives": gives(state, data, worn)} if worn is not None else None,
        },
    )
    return {"better_gear": f"{item.name}, now in the pack"}


def gives(state: GameState, data: GameData, item: Item) -> dict[str, int]:
    """What a weapon or armour does for this character now, as the player reads it."""
    grown = boon_growth(state, data, item.id)
    if item.kind == "weapon":
        return {"chance": item.attack_bonus + grown, "damage": item.damage + grown}
    return {"less_hp": data.combat.blow_cost(state.tier, item.block_percent + grown)}


def _earns(state: GameState, foe: Foe) -> bool:
    """An elite brought down or settled. One that paid no experience does not count: a companion's extra foe,
    one a wave carried off, a person settled with before."""
    if foe.threat != "elite" or foe.hp > 0 or foe.extra or foe.swept:
        return False
    return not (foe.settled and foe.creature is None and settled_before(state, foe.name))


def won(sim: Simulation, fight: Fight) -> None:
    """After a won fight, before it closes and before the levels it paid for come."""
    foe = next((f for f in fight.foes if _earns(sim.state, f)), None)
    if foe is not None:
        find(sim, foe.name)


def counted(state: GameState, data: GameData, item: Item) -> dict[str, int]:
    """For an item bought, given or made: it counts as the last step when it lifts the character's place."""
    if item.kind not in ("weapon", "armour"):
        return {}
    better = _steps_met(data, item.kind, number(state, data, item)) > _place(state, data, item.kind)
    return {"step": state.steps} if better else {}


def told(events: list[tuple[str, dict[str, Any]]], data: GameData) -> list[str]:
    """What a fight's end found, for the narrator."""
    found = [p for t, p in events if t == "item_changed" and "gives" in p]
    names = [(item.name if (item := data.item_of(p["item"])) else p["item"], p["reason"]) for p in found]
    return [
        f"Better gear comes to the character from {who}, taken or handed over: {name}. It is in the pack, "
        "not in use."
        for name, who in names
    ]
