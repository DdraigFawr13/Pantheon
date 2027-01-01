"""Per-copy work on catalogue items. Index zero is the selected copy. Plain tails stay implicit."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

if TYPE_CHECKING:
    from pantheon.engine.state import GameState
    from pantheon.engine.timeline import Simulation
    from pantheon.world.schemas import GameData, Item

STATS = ("vigor", "agility", "intellect", "resolve", "presence")
POOLS = ("mana", "stamina")


Rune = Literal["", "mana", "stamina", "vigor", "agility", "intellect", "resolve", "presence"]


class Finish(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    stars: int = Field(default=0, ge=0, le=5)
    tier: int = Field(default=0, ge=0, le=8)
    rune: Rune = ""
    spent: int = Field(default=0, ge=0, le=7)

    @model_validator(mode="after")
    def validate_charges(self) -> Finish:
        if self.spent > self.capacity:
            raise ValueError("Spent charges exceed the enchantment's capacity")
        return self

    @property
    def capacity(self) -> int:
        return 2 + self.stars if self.rune in POOLS else 0

    @property
    def remaining(self) -> int:
        return max(0, self.capacity - self.spent)


PLAIN = Finish()


def copy_at(state: GameState, key: str, index: int = 0) -> Finish:
    rows = state.finishes.get(key, [])
    return rows[index] if 0 <= index < len(rows) else PLAIN


def _store(state: GameState, key: str, rows: list[Finish]) -> None:
    while rows and rows[-1] == PLAIN:
        rows.pop()
    if rows:
        state.finishes[key] = rows
    else:
        state.finishes.pop(key, None)


def set_copy(state: GameState, key: str, index: int, work: Finish) -> None:
    rows = state.finishes.get(key, [])
    rows.extend([PLAIN] * (index + 1 - len(rows)))
    rows[index] = work
    _store(state, key, rows)


def select(state: GameState, key: str, index: int) -> None:
    first, other = copy_at(state, key), copy_at(state, key, index)
    set_copy(state, key, index, first)
    set_copy(state, key, 0, other)


def worked(state: GameState, key: str) -> int:
    """How many copies of this item have work on them."""
    return sum(1 for r in state.finishes.get(key, []) if r != PLAIN)


def plain_copy(state: GameState, key: str) -> int:
    """The last copy with no work on it. One is there: the caller has counted."""
    rows = state.finishes.get(key, [])
    if state.inventory.get(key, 0) > len(rows):
        return len(rows)
    return next(i for i in range(len(rows) - 1, -1, -1) if rows[i] == PLAIN)


def remove(state: GameState, key: str, count: int, copy: int | None = None) -> None:
    """Lose the copy named, or else plain spares first, then the last spare, and the first copy last."""
    rows = state.finishes.get(key, [])
    if copy is not None and copy < len(rows):
        rows.pop(copy)
    while len(rows) > count:
        rows.pop(next((i for i in range(len(rows) - 1, 0, -1) if rows[i] == PLAIN), len(rows) - 1))
    _store(state, key, rows)


def transfer(state: GameState, old: str | None, new: str, worn: bool) -> None:
    piece = copy_at(state, old) if old else PLAIN
    if old and old in state.finishes:
        rows = state.finishes[old]
        rows.pop(0)
        _store(state, old, rows)
    if worn:
        if new in state.finishes or piece != PLAIN:
            _store(state, new, [piece, *state.finishes.get(new, [])])
    elif piece != PLAIN:
        set_copy(state, new, state.inventory.get(new, 0), piece)


def recharge(state: GameState) -> None:
    for key, rows in state.finishes.items():
        state.finishes[key] = [r.model_copy(update={"spent": 0}) if r.spent else r for r in rows]


def _tier(item: Item, work: Finish) -> int:
    return max(1, item.tier, work.tier)


def bonus(data: GameData, item: Item, work: Finish) -> int:
    """What the work adds: a weapon's damage, an armour's block points or a charm's hundredths. What the piece
    is by itself has its own tier's numbers already."""
    terms = data.crafts.work
    if terms is None or work == PLAIN or item.kind not in terms.stars:
        return 0
    added = terms.stars[item.kind][work.stars - 1] if work.stars else 0
    added *= _tier(item, work) if item.kind == "weapon" else 1
    return added + (_tier(item, work) - max(1, item.tier)) * terms.raise_[item.kind]


def active(state: GameState, slot: str) -> Finish:
    if slot == "weapon" and state.conjured:
        return PLAIN
    return copy_at(state, state.equipped.get(slot, ""))


def stat_bonuses(state: GameState, data: GameData, stat: str, making: bool) -> list[tuple[str, int]]:
    """The rune for this stat on what is in use. One works, however many pieces carry it (D-309). `making`:
    the roll makes a new weapon, so the one in use is not in hand."""
    if not state.finishes or data.crafts.work is None:
        return []
    for slot, key in state.equipped.items():
        item = data.item_of(key)
        if item is not None and not (making and slot == "weapon") and active(state, slot).rune == stat:
            return [(f"{state.own_names.get(key, item.name)} ({stat})", data.crafts.work.rune)]
    return []


def trigger(sim: Simulation, slot: str) -> None:
    """A landed weapon attack, a damaging exchange or a matching charm check. Never during previews."""
    state = sim.state
    work = active(state, slot)
    if not work.remaining or state.hp <= 0:
        return
    key = state.equipped[slot]
    item = sim.rules.data.item_of(key)
    assert item
    amount = min(2 + _tier(item, work), state.mana_spent if work.rune == "mana" else state.stamina_spent)
    if amount > 0:
        sim.emit(
            "gear_triggered",
            {
                "item": key,
                "name": state.own_names.get(key, item.name),
                "pool": work.rune,
                "amount": amount,
                "left": work.remaining - 1,
            },
        )


_WHEN = {"weapon": "when a weapon attack of yours hits", "armour": "when an attack takes HP from you"}


def effect(data: GameData, item: Item, work: Finish) -> str:
    """What the rune does, for the gear list."""
    from pantheon.engine.checks import adds

    if not work.rune or data.crafts.work is None:
        return "No rune"
    if work.rune in STATS:
        return f"Rune: {adds(data.crafts.work.rune)} on {work.rune.capitalize()} rolls"
    when = _WHEN.get(item.kind, f"when you roll for {item.check}")
    return (
        f"Rune: you get up to {2 + _tier(item, work)} {work.rune} back {when}. "
        f"{work.remaining} of {work.capacity} uses left until a full rest"
    )


def describe(data: GameData, item: Item, work: Finish) -> str:
    from pantheon.engine.checks import adds

    extra = bonus(data, item, work)
    stats = {
        "weapon": f"{adds(item.attack_bonus)} to hit, {item.damage + extra} more damage",
        "armour": f"{item.block_percent + extra} block points"
        + (", and a big attack always keeps at least 3 points" if extra else ""),
        "charm": f"{adds(item.check_bonus + extra)} {item.check}",
    }[item.kind]
    stars = f"{work.stars} of 5 stars"
    return f"Tier {_tier(item, work)}, {item.rarity}, {stars}. {stats}. {effect(data, item, work)}."


def mark(work: Finish) -> str:
    """The copy as the player saw it, on each of its keys: a tap on a list that is out of date, or a second
    tap on the same button, names a copy that is gone and is refused (D-309)."""
    return f"{work.stars}.{work.tier}.{work.rune or 'none'}"


def raised_price(data: GameData, item: Item, work: Finish) -> int:
    """The salvage for one more tier: what the stars on the piece would have cost more at that tier. So stars
    first and then the tier cost the same as the tier first and then the stars (D-309)."""
    terms = data.crafts.work
    return sum(terms.star_cost[: work.stars]) if terms is not None else 0


def stars_open(state: GameState, data: GameData) -> int:
    """How many stars a piece can have at the character's level."""
    terms = data.crafts.work
    return sum(state.steps >= level for level in terms.star_level) if terms is not None else 0


def found(state: GameState, data: GameData, stars: int, rune: Rune, tier: int) -> Finish:
    """The work on a piece that is found: never more than the character could have put on it (D-309)."""
    terms = data.crafts.work
    open_ = terms is not None and state.steps >= terms.rune_level
    return Finish(stars=min(stars, stars_open(state, data)), rune=rune if open_ else "", tier=tier)


def later(state: GameState, data: GameData, work: Finish) -> str:
    """What opens next for this piece, and at which level."""
    terms, unit = data.crafts.work, "Level" if state.level else "Renown"
    if terms is None:
        return ""
    said = []
    if stars_open(state, data) <= work.stars < 5:
        said.append(f"the next star opens at {unit} {terms.star_level[work.stars]}")
    if state.steps < terms.rune_level:
        said.append(f"runes open at {unit} {terms.rune_level}")
    told = ", and ".join(said)
    return f"{told[0].upper()}{told[1:]}." if told else ""


def options(state: GameState, data: GameData, item: Item, index: int) -> list[dict[str, Any]]:
    from pantheon.engine.professions import usable

    terms, improve = data.crafts.work, data.crafts.improve
    if terms is None or improve is None or item.keepsake or item.oath_item or not item.equippable:
        return []
    work, actions = copy_at(state, item.id, index), []
    tier = _tier(item, work)

    def add(key: str, label: str, new: Finish, **cost: int) -> None:
        costs = [
            {
                "material": material,
                "name": row.name if (row := data.item_of(material)) is not None else material,
                "cost": n,
                "have": usable(state, data, material),
            }
            for kind, n in cost.items()
            if n and (material := improve.salvage if kind == "salvage" else terms.glass)
        ]
        actions.append(
            {
                "key": f"{item.id}:{index}:{key}:{mark(work)}",
                "label": label,
                "costs": costs,
                "after": describe(data, item, new),
                "work": new.model_dump(),
            }
        )

    if work.stars < stars_open(state, data):
        more = work.model_copy(update={"stars": work.stars + 1})
        add("star", "Add a star", more, salvage=tier * terms.star_cost[work.stars])
    if tier < min(8, state.tier) and work.stars >= terms.raise_from:
        more = work.model_copy(update={"tier": tier + 1})
        add("raise", f"Raise to Tier {tier + 1}", more, glass=tier, salvage=raised_price(data, item, work))
    for rune in (*STATS, *POOLS) if state.steps >= terms.rune_level else ():
        if rune != work.rune:
            label = f"{'Change the rune to' if work.rune else 'Add a rune of'} {rune.capitalize()}"
            add(rune, label, work.model_copy(update={"rune": rune, "spent": 0}), glass=tier)
    return actions


def tune(sim: Simulation, what: str) -> None:
    """The player's command: `item:copy:work`, and after it the copy's `mark` when it comes from a button."""
    from pantheon.engine.professions import spend
    from pantheon.engine.timeline import Rejected

    state, data = sim.state, sim.rules.data
    if state.fight or state.downed or state.dead or state.retired:
        raise Rejected("you can work on gear only outside a fight, and while you are on your feet")
    key, copy, wanted, seen = (*what.split(":"), "", "", "")[:4]
    item = data.item_of(key)
    asked = re.fullmatch(r"[^:]+:[0-9]{1,8}:[^:]+(:[^:]+)?", what)
    if item is None or not item.equippable or asked is None:
        raise Rejected("name a piece, its copy and the work, such as dagger:0:star")
    index = int(copy)
    if index >= state.inventory.get(item.id, 0) or index > len(state.finishes.get(item.id, [])):
        raise Rejected("that copy is not in your pack any more")
    if seen and seen != mark(copy_at(state, item.id, index)):
        raise Rejected(f"that {item.name} has changed since you looked. Look at it again")
    if wanted == "select" and index and item.id in state.finishes:
        sim.emit("gear_selected", {"item": item.id, "index": index, "slot": item.kind})
        return
    row = next((a for a in options(state, data, item, index) if a["key"].split(":")[2] == wanted), None)
    if row is None:
        raise Rejected(f"that work can't be done on this {item.name}")
    if short := [c for c in row["costs"] if c["cost"] > c["have"]]:
        told = (f"{c['cost']} {c['name']} (you have {c['have']})" for c in short)
        raise Rejected(f"you need {' and '.join(told)}")
    spend(sim, {c["material"]: c["cost"] for c in row["costs"]}, f"{row['label']}: {item.name}")
    said = {"name": item.name, "work": row["work"], "summary": row["after"]}
    sim.emit("gear_tuned", {"item": item.id, "index": index, **said})


def copies(state: GameState, data: GameData, item: Item) -> list[tuple[int, int, Finish]]:
    """The copies in the pack as (the first's index, how many, work), the plain ones at the end as one."""
    count, rows = state.inventory.get(item.id, 0), state.finishes.get(item.id, [])[:]
    found = [(i, 1, r) for i, r in enumerate(rows[:count])]
    return [*found, (len(rows), count - len(rows), PLAIN)] if count > len(rows) else found


def next_lost(state: GameState, data: GameData, key: str) -> str:
    """The work that goes with the spare copy lost next, in brackets, or nothing when that one is plain."""
    item, rows = data.item_of(key), state.finishes.get(key, [])
    if item is None or not rows or state.inventory.get(key, 0) > len(rows) or PLAIN in rows[1:]:
        return ""
    return f" ({describe(data, item, rows[-1]).rstrip('.')})"


def leaves(state: GameState, data: GameData, item: Item, quantity: int, copy: int | None) -> dict[str, Any]:
    """Which copies go when the story takes some away: what goes on the event. Refused while it is not clear,
    as an upgraded piece must not go in place of a plain one (D-309)."""
    from pantheon.engine.timeline import Rejected

    if item.id not in state.finishes:
        return {}
    held = copies(state, data, item)
    everything = quantity >= state.inventory.get(item.id, 0)
    if copy is None and not everything and len({(r.stars, r.tier, r.rune) for _, _, r in held}) > 1:
        listed = "; ".join(f"copy {i}: {describe(data, item, r)}" for i, _, r in held)
        raise Rejected(f"the copies of {item.name} differ: ask which one goes, and name its copy. {listed}")
    if copy is None:
        return {"lost": [describe(data, item, r) for _, _, r in held if r != PLAIN]} if everything else {}
    if quantity != 1 or copy not in [i for i, _, _ in held]:
        raise Rejected("name one copy from the list, and let it go alone")
    work = copy_at(state, item.id, copy)
    return {"copy": copy, **({"lost": [describe(data, item, work)]} if work != PLAIN else {})}


def workshop(state: GameState, data: GameData) -> dict[str, list[dict[str, Any]]]:
    found = {}
    for key in state.inventory:
        item = data.item_of(key)
        if not item or not item.equippable or item.oath_item or item.keepsake:
            continue
        rows = []
        for index, many, work in copies(state, data, item):
            actions = options(state, data, item, index) if state.fight is None else []
            rows.append(
                {
                    "index": index,
                    "count": many,
                    "summary": describe(data, item, work),
                    "stars": work.stars,
                    "rune": work.rune,
                    "charges": work.remaining,
                    "capacity": work.capacity,
                    "bonus": bonus(data, item, work),
                    "tier": _tier(item, work),
                    "select": f"{key}:{index}:select:{mark(work)}" if index else None,
                    "later": later(state, data, work),
                    "actions": [{k: v for k, v in a.items() if k != "work"} for a in actions],
                }
            )
        found[key] = rows
    return found
