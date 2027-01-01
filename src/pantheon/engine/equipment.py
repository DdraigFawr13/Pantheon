"""Per-copy work on catalogue items. Index zero is the selected copy. Plain tails stay implicit."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

if TYPE_CHECKING:
    from pantheon.engine.state import GameState
    from pantheon.engine.timeline import Simulation
    from pantheon.world.schemas import GameData, Item

STATS = ("vigor", "agility", "intellect", "resolve", "presence")
POOLS = ("mana", "stamina")


class Finish(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    stars: int = Field(default=0, ge=0, le=5)
    tier: int = Field(default=0, ge=0, le=8)
    rune: Literal["", "mana", "stamina", "vigor", "agility", "intellect", "resolve", "presence"] = ""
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


def remove(state: GameState, key: str, count: int) -> None:
    """Lose plain spares first, then the last spare. Never silently move a rune to another item."""
    rows = state.finishes.get(key, [])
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


def bonus(item: Item, work: Finish) -> int:
    """Flat damage, armour percentage points or check points. Catalogue tiers already price their base."""
    tier = max(item.tier, work.tier, 1)
    raised = tier - max(1, item.tier)
    if item.kind == "weapon":
        return work.stars * tier + raised * 6
    if item.kind == "armour":
        return work.stars + raised * 2
    return 5 * (work.stars + raised)


def active(state: GameState, slot: str) -> Finish:
    if slot == "weapon" and state.conjured:
        return PLAIN
    return copy_at(state, state.equipped.get(slot, ""))


def stat_bonuses(state: GameState, data: GameData, stat: str, casting: bool) -> list[tuple[str, int]]:
    if not state.finishes:
        return []
    return [
        (f"{state.own_names.get(key, item.name)} ({stat})", 5)
        for slot, key in state.equipped.items()
        if not (casting and slot == "weapon")
        and active(state, slot).rune == stat
        and (item := data.item_of(key)) is not None
    ]


def trigger(sim: Simulation, slot: str) -> None:
    """A landed weapon attack, a damaging exchange or a matching charm check. Never during previews."""
    state = sim.state
    work = active(state, slot)
    if not work.remaining or state.hp <= 0:
        return
    key = state.equipped[slot]
    item = sim.rules.data.item_of(key)
    assert item
    amount = min(
        2 + max(item.tier, work.tier, 1), state.mana_spent if work.rune == "mana" else state.stamina_spent
    )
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


def effect(item: Item, work: Finish) -> str:
    if not work.rune:
        return "No enchantment"
    if work.rune in STATS:
        return f"+1 on {work.rune.capitalize()} rolls while equipped"
    when = {
        "weapon": "a weapon hit",
        "armour": "taking damage in an exchange",
        "charm": f"a {item.check} check",
    }[item.kind]
    return (
        f"Restore up to {2 + max(1, item.tier, work.tier)} {work.rune} after {when}. "
        f"{work.remaining}/{work.capacity} charges. Full rest refills them."
    )


def describe(item: Item, work: Finish) -> str:
    from pantheon.engine.checks import adds

    extra = bonus(item, work)
    stats = {
        "weapon": f"{adds(item.attack_bonus)} to hit · +{item.damage + extra} damage",
        "armour": f"{item.block_percent + extra} block points"
        + (" (upgrades leave at least 3 points of a large blow before guard)" if extra else ""),
        "charm": f"{adds(item.check_bonus + extra)} {item.check}",
    }[item.kind]
    return (
        f"Tier {max(1, item.tier, work.tier)} · {item.rarity.title()} · {work.stars}/5 stars · "
        f"{stats} · {effect(item, work)}"
    )


def options(state: GameState, item: Item, index: int) -> list[dict[str, Any]]:
    if item.keepsake or item.oath_item or not item.equippable:
        return []
    work = copy_at(state, item.id, index)
    tier = max(1, item.tier, work.tier)
    actions = []

    def add(key: str, label: str, material: str, n: int, new: Finish) -> None:
        actions.append(
            {
                "key": f"{item.id}:{index}:{key}",
                "label": label,
                "material": material,
                "cost": n,
                "have": state.inventory.get(material, 0),
                "after": describe(item, new),
                "work": new.model_dump(),
            }
        )

    if work.stars < 5:
        add(
            "star",
            "Add a star",
            "salvage",
            tier * (work.stars + 1),
            work.model_copy(update={"stars": work.stars + 1}),
        )
    if tier < min(8, state.tier) and work.stars >= 3:
        add(
            "raise",
            f"Raise to Tier {tier + 1}",
            "stairglass",
            tier,
            work.model_copy(update={"tier": tier + 1}),
        )
    for rune in (*STATS, *POOLS):
        if rune != work.rune:
            add(
                rune,
                ("Replace with " if work.rune else "Enchant with ") + rune.capitalize(),
                "stairglass",
                tier,
                work.model_copy(update={"rune": rune, "spent": 0}),
            )
    return actions


def tune(sim: Simulation, what: str) -> None:
    from pantheon.engine.timeline import Rejected

    state, data = sim.state, sim.rules.data
    if state.fight or state.downed or state.dead or state.retired:
        raise Rejected("Work on equipment outside combat while able to act")
    bits = what.split(":")
    item = data.item_of(bits[0])
    if (
        not item
        or not item.equippable
        or len(bits) != 3
        or not bits[1].isascii()
        or not bits[1].isdigit()
        or len(bits[1]) > 8
    ):
        raise Rejected("Choose an equipment copy and a listed improvement")
    index = int(bits[1])
    if index >= state.inventory.get(item.id, 0) or index > len(state.finishes.get(item.id, [])):
        raise Rejected("That copy is no longer in your pack")
    if bits[2] == "select" and index and item.id in state.finishes:
        sim.emit("gear_selected", {"item": item.id, "index": index, "slot": item.kind})
        return
    row = next((a for a in options(state, item, index) if a["key"] == what), None)
    if not row or row["cost"] > row["have"]:
        raise Rejected("That improvement is unavailable or you lack its materials")
    sim.emit("item_changed", {"item": row["material"], "quantity": -row["cost"], "reason": row["label"]})
    sim.emit(
        "gear_tuned",
        {"item": item.id, "index": index, "name": item.name, "work": row["work"], "summary": row["after"]},
    )


def workshop(state: GameState, data: GameData) -> dict[str, list[dict[str, Any]]]:
    found = {}
    for key, count in state.inventory.items():
        item = data.item_of(key)
        if not item or not item.equippable or item.oath_item or item.keepsake:
            continue
        rows = []
        for index in range(min(count, len(state.finishes.get(key, [])) + 1)):
            work = copy_at(state, key, index)
            actions = options(state, item, index) if state.fight is None else []
            rows.append(
                {
                    "index": index,
                    "count": count - index if index == len(state.finishes.get(key, [])) else 1,
                    "summary": describe(item, work),
                    "stars": work.stars,
                    "rune": work.rune,
                    "charges": work.remaining,
                    "capacity": work.capacity,
                    "bonus": bonus(item, work),
                    "tier": max(1, item.tier, work.tier),
                    "select": f"{key}:{index}:select" if index else None,
                    "actions": [{k: v for k, v in a.items() if k != "work"} for a in actions],
                }
            )
        found[key] = rows
    return found
