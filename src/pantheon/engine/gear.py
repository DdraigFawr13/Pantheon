"""Better gear that turns up as a character grows (MF9.S2b, D-222, D-230; docs/specs/growth.md "The list").

Two ladders, weapons and armour, in `rewards.yaml` `gear`. A step is due at Levels 2, 5, 8 and every third
one after, whenever the last one came (MF18.S6b, D-256 "S6a"); the next elite beaten or settled, rift floor
cleared or bounty paid then finds it. Steps don't add up: one find answers for every level so far. The item
goes in the pack: only the player puts it on. The one state kept is `GameState.gear_step`, the level of the
last step.

For the four trades that improve gear, a step comes two levels after the last one, as a rare part in place of
a find (MF12.S5c, D-238; docs/specs/crafting.md). `improve.py` says what they do with it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pantheon.engine import equipment
from pantheon.engine.oaths import boon_growth
from pantheon.engine.state import Fight, Foe, GameState, settled_before
from pantheon.engine.timeline import Simulation
from pantheon.engine.traits import trait_of
from pantheon.world.schemas import GameData, Item


def number(state: GameState, data: GameData, item: Item) -> int:
    """What an item is measured by on its ladder: a weapon's damage, armour's block, with an Oath's growth."""
    return base_number(state, data, item) + equipment.bonus(item, equipment.copy_at(state, item.id))


def after_armour(state: GameState, data: GameData, item: Item, points: int) -> int:
    """Extra work cannot erase the last three points. Preserve native protection and later active guards."""
    left = max(0, points - base_number(state, data, item))
    extra = equipment.bonus(item, equipment.copy_at(state, item.id))
    return max(min(3, left), left - extra)


def base_number(state: GameState, data: GameData, item: Item) -> int:
    """Removable work never disqualifies a base piece from a better crafting step."""
    return (item.damage if item.kind == "weapon" else item.block_percent) + boon_growth(state, data, item.id)


def _ladder(data: GameData, kind: str) -> list[Item]:
    terms = data.rewards.gear
    ids = (terms.weapons if kind == "weapon" else terms.armour) if terms is not None else ()
    return [item for i in ids if (item := data.item_of(i)) is not None]


def place(state: GameState, data: GameData, kind: str) -> int:
    """How many steps the best item owned equals or beats, also one that is no step itself."""
    owned = (data.item_of(i) for i in state.inventory)
    best = max((base_number(state, data, i) for i in owned if i is not None and i.kind == kind), default=0)
    return _steps_met(data, kind, best)


def step_number(data: GameData, step: Item) -> int:
    """Where a step stands in its ladder, from 1."""
    return [s.id for s in _ladder(data, step.kind)].index(step.id) + 1


def _steps_met(data: GameData, kind: str, best: int) -> int:
    return sum(1 for s in _ladder(data, kind) if (s.damage or s.block_percent) <= best)


def no_armour(state: GameState, data: GameData) -> bool:
    """Whether wearing armour would cost the character something: weapons come first then."""
    terms, trait = data.rewards.gear, trait_of(state, data)
    skills = terms.no_armour_skills if terms is not None else ()
    return (trait is not None and bool(trait.defence_stats)) or any(s in state.skills for s in skills)


def above(state: GameState, data: GameData, kind: str) -> Item | None:
    """The step after the character's place, never below their tier's first and never above their tier."""
    ladder, tier = _ladder(data, kind), max(1, state.tier)
    first = next((n for n, s in enumerate(ladder) if s.tier == tier), len(ladder))
    at = max(place(state, data, kind), first)
    return ladder[at] if at < len(ladder) and ladder[at].tier <= tier else None


def works(state: GameState, data: GameData) -> tuple[str, ...]:
    """The kinds the character's trade can improve."""
    trade = data.crafts.trades.get(state.profession or "")
    return tuple(trade.works) if trade is not None and data.crafts.improve is not None else ()


def by_part(state: GameState, data: GameData) -> tuple[str, ...]:
    """The kinds whose steps come to this character as rare parts, never as a find."""
    bare = no_armour(state, data)
    return tuple(k for k in works(state, data) if not (bare and k == "armour"))


def next_step(state: GameState, data: GameData) -> Item | None:
    """What a due step pays: the ladder where the character stands lower, a tie to armour, else the other. A
    kind that parts pay for is passed over; who goes without armour still finds none before their weapons."""
    bare, parts = no_armour(state, data), by_part(state, data)
    weapon_first = bare or place(state, data, "weapon") < place(state, data, "armour")
    for kind in ("weapon", "armour") if weapon_first else ("armour", "weapon"):
        if (step := above(state, data, kind)) is None:
            continue
        if kind not in parts:
            return step
        if bare:
            return None
    return None


def part_due(state: GameState, data: GameData) -> bool:
    """Whether the next deed pays a rare part: none is held, it is time, and it could improve something."""
    terms, improve = data.rewards.gear, data.crafts.improve
    if terms is None or improve is None or state.dead or state.inventory.get(improve.part):
        return False
    if not _time(state, terms.first_level, terms.part_every_levels):
        return False
    return any(above(state, data, kind) is not None for kind in by_part(state, data))


def _time(state: GameState, first: int, every: int) -> bool:
    if state.gear_step is None:  # Also a save from before this rule: one is due at once.
        return state.steps >= first
    return state.steps - state.gear_step >= every


def due(state: GameState, data: GameData) -> bool:
    """Whether the next deed finds a step: a gear level was reached since the last one came. For who improves
    gear it stays three levels after the last step, so that a find never crowds their rare parts."""
    terms = data.rewards.gear
    if terms is None or state.dead:
        return False
    if by_part(state, data):
        return _time(state, terms.first_level, terms.every_levels)
    reached = [n for n in range(terms.first_level, state.steps + 1, terms.every_levels)]
    return bool(reached) and (state.gear_step is None or state.gear_step < reached[-1])


def _left(state: GameState, data: GameData, kinds: tuple[str, ...]) -> int:
    """How many steps of these ladders are still above the character in their tier."""
    tier, found = max(1, state.tier), 0
    for kind in kinds:
        ladder = _ladder(data, kind)
        found += sum(1 for s in ladder[place(state, data, kind) :] if s.tier == tier)
    return found


def coming(state: GameState, data: GameData) -> str:
    """`part` or `find` while the next deed pays a step, else empty."""
    if part_due(state, data):
        return "part"
    return "find" if due(state, data) and next_step(state, data) is not None else ""


def levels(state: GameState, data: GameData, last: int) -> dict[int, str]:
    """The levels up to `last` that bring a step, each `find` or `part`, for the road the player reads: those
    behind them, and as many ahead as their tier still has steps for."""
    terms = data.rewards.gear
    if terms is None:
        return {}
    if by_part(state, data):
        return _crafter_levels(state, data, last)
    all_ = list(range(terms.first_level, last + 1, terms.every_levels))
    left, now = _left(state, data, ("weapon", "armour")), state.steps
    if coming(state, data):
        if now in all_:
            now -= 1  # This level's own step is still to come.
        else:
            left -= 1  # One from a level behind them comes first.
    ahead = [n for n in all_ if n > now][: max(0, left)]
    return dict.fromkeys([n for n in all_ if n <= now] + ahead, "find")


def _crafter_levels(state: GameState, data: GameData, last: int) -> dict[int, str]:
    """For who improves gear: what came, at the level it came, then what comes if each step is found at once
    and each part used. A part comes two levels after the last step, and once no part is left to use, a find
    of the other kind three levels after it (D-265)."""
    terms, improve, parts = data.rewards.gear, data.crafts.improve, by_part(state, data)
    assert terms is not None and improve is not None  # `by_part` names no kind without them.
    others = tuple(k for k in ("weapon", "armour") if k not in parts)
    held = state.inventory.get(improve.part, 0)
    left = {"part": _left(state, data, parts) - held, "find": _left(state, data, others)}
    every = {"part": terms.part_every_levels, "find": terms.every_levels}
    came = {n: kind for n, kind in state.gear_came.items() if n <= last}
    at = state.gear_step
    if kind := coming(state, data):  # Due now, so this level brings it.
        came[state.steps], at = kind, state.steps
        left[kind] -= 1
    for n in range(state.steps + 1, last + 1):
        for kind in ("part", "find"):
            if left[kind] > 0 and (n >= terms.first_level if at is None else n - at >= every[kind]):
                came[n], at = kind, n
                left[kind] -= 1
                break
    return came


def find(sim: Simulation, source: str) -> dict[str, Any]:
    """Pay the step that is due, if any. Returns it for a tool's result, so the narrator can tell of it."""
    state, data = sim.state, sim.rules.data
    if part_due(state, data):
        return _find_part(sim, source)
    item = next_step(state, data) if due(state, data) else None
    if item is None:
        return {}
    sim.emit(
        "item_changed",
        {
            "item": item.id,
            "quantity": 1,
            "reason": source,
            "step": state.steps,
            **beside(state, data, item, new=True),
        },
    )
    return {"better_gear": f"{item.name}, now in the pack"}


def beside(state: GameState, data: GameData, item: Item, *, new: bool = False) -> dict[str, Any]:
    """What a piece does for the character, and what the one in use does, as an event keeps them."""
    worn = data.item_of(state.equipped.get(item.kind, ""))
    used = None
    if worn is not None:
        used = {"item": worn.id, "called": called(state, worn), "gives": gives(state, data, worn)}
    if item.kind == "weapon" and state.conjured:
        from pantheon.engine import weapon_magic
        from pantheon.engine.checks import STEP

        used = {
            "item": "active_weapon_magic",
            "called": weapon_magic.name(state.conjured),
            "gives": {
                "chance": weapon_magic.HIT_BONUS * STEP,
                "damage": weapon_magic.damage(state)
                + (weapon_magic.edge(state) if state.edge_attacks else 0),
            },
        }
    return {"gives": gives(state, data, item, "" if new else None), "in_use": used}


def _find_part(sim: Simulation, source: str) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    assert data.crafts.improve is not None  # `part_due` checked it.
    part = data.crafts.improve.part
    use = {"improves": [vars(o) for o in offers(state, data)]}
    sim.emit("item_changed", {"item": part, "quantity": 1, "reason": source, "step": state.steps, **use})
    return {"rare_part": _part_told(use["improves"])}


@dataclass(frozen=True)
class Offer:
    """What a rare part would do for one kind: the piece that becomes the step, or none if one is made new."""

    kind: str
    piece: str | None  # As the player calls it.
    was: dict[str, int] | None
    step: str
    now: dict[str, int]


def piece(state: GameState, data: GameData, kind: str) -> Item | None:
    """What an improvement works on: the one in use, else the best one carried, never an Oath's."""
    owned = [i for k in state.inventory if (i := data.item_of(k)) is not None]
    owned = [i for i in owned if i.kind == kind and not i.oath_item]
    in_use = next((i for i in owned if i.id == state.equipped.get(kind)), None)
    return in_use or max(owned, key=lambda i: number(state, data, i), default=None)


def offers(state: GameState, data: GameData) -> list[Offer]:
    """Everything the character's trade could improve with a rare part, in the trade's order."""
    found = []
    for kind in works(state, data):
        if (step := above(state, data, kind)) is None:
            continue
        old = piece(state, data, kind)
        was = None if old is None else gives(state, data, old)
        name = None if old is None else called(state, old)
        found.append(Offer(kind, name, was, step.name, gives(state, data, step, old.id if old else "")))
    return found


def called(state: GameState, item: Item) -> str:
    """An item's name as the player knows it: the one they gave or kept, or the item's own."""
    return state.own_names.get(item.id, item.name)


def carried_as(state: GameState, item: Item) -> tuple[str, int]:
    """The name and count of a line in the pack. Beside a named copy, any others keep the item's own name."""
    n = state.inventory.get(item.id, 0)
    if item.id not in state.own_names or n < 2:
        return called(state, item), n
    return f"{called(state, item)} and {n - 1} {item.name}", 1


def gives(state: GameState, data: GameData, item: Item, source: str | None = None) -> dict[str, int]:
    """What a weapon or armour does for this character now, as the player reads it."""
    grown = boon_growth(state, data, item.id)
    added = equipment.bonus(item, equipment.copy_at(state, source if source is not None else item.id))
    if item.kind == "weapon":
        return {"chance": item.attack_bonus + grown, "damage": item.damage + grown + added}
    return {"less_hp": data.combat.blow_cost(state.tier, item.block_percent + grown + added)}


def _earns(state: GameState, foe: Foe) -> bool:
    """An elite brought down or settled. One that paid no experience does not count: a companion's extra foe,
    one a wave carried off, a person settled with before."""
    if foe.worth != "elite" or foe.hp > 0 or foe.for_nothing or foe.swept:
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
    better = _steps_met(data, item.kind, base_number(state, data, item)) > place(state, data, item.kind)
    return {"step": state.steps} if better else {}


def told(events: list[tuple[str, dict[str, Any]]], data: GameData) -> list[str]:
    """What a fight's end found, for the narrator."""
    found = [p for t, p in events if t == "item_changed" and "gives" in p]
    parts = [p for t, p in events if t == "item_changed" and "improves" in p]
    names = [(item.name if (item := data.item_of(p["item"])) else p["item"], p["reason"]) for p in found]
    return [
        f"Better gear comes to the character from {who}, taken or handed over: {name}. It is in the pack, "
        "not in use."
        for name, who in names
    ] + [f"From {p['reason']}: {_part_told(p['improves'])}" for p in parts]


def _part_told(improves: list[dict[str, Any]]) -> str:
    can = " or ".join(f"their {o['piece']}" if o["piece"] else f"a new {o['kind']}" for o in improves)
    return (
        "a rare part, now in the pack. Say what it is as a thing (a claw, a buckled plate). With it the "
        f"character's own trade can improve {can}, with `craft`."
    )
