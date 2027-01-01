"""Rewards the engine sizes: XP by tier, XP for foes brought down, loot rolls, coin and items (ENG-09, D-047).

The narrator names the kind of a reward; every amount here comes from `world/data/rewards.yaml` and
`world/data/items.yaml`, and every roll from the `loot` stream (GAME-01).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pantheon.engine import big_deeds, equipment, talents
from pantheon.engine.affinity import on as on_affinity_rules
from pantheon.engine.progression import gain_xp, random_skill_shard
from pantheon.engine.state import Foe, GameState, plain_xp
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import GameData

LEVELS_PER_TIER = 10
PAID_AS = {"standard": "a standard foe", "elite": "an elite"}  # What a plan can have weakened (D-232).


def _tier_xp(tier: int) -> int:
    """A tier's XP on the plain curve, without what D-256 adds to the first: that slows Tier 1 alone."""
    first = (tier - 1) * LEVELS_PER_TIER + 1
    return sum(plain_xp(level) for level in range(first, first + LEVELS_PER_TIER))


def tier_scale(tier: int, data: GameData) -> float:
    """How much larger rewards are at this tier, so each tier takes about `tier_time_growth` times the last.

    Tier 2 needs far more XP than Tier 1 (the canon curve); rewards grow by that ratio, divided by the growth
    in play time D-014 asks for.
    """
    if tier <= 1:
        return 1.0
    growth = data.rewards.tier_time_growth ** (tier - 1)
    return _tier_xp(tier) / _tier_xp(1) / growth


def scaled(amount: int, state: GameState, data: GameData) -> int:
    """Coin and other non-XP rewards: one scale for the whole tier."""
    return round(amount * tier_scale(state.tier, data))


def xp_scale(state: GameState, data: GameData) -> float:
    """How much larger XP rewards are for the level the character is working toward (D-134).

    Tier 1 keeps its rising curve (scale 1). From Tier 2 on, every level of a tier takes the same play time,
    the tier's time divided by its ten levels, so the tier still takes `tier_time_growth` times the last but
    its first levels no longer come about twice as fast as the last tier's (playtest to Tier 2, 2026-12-08).
    """
    tier, level = state.tier, state.level
    first = (tier - 1) * LEVELS_PER_TIER + 1
    if tier <= 1 or not first <= level < first + LEVELS_PER_TIER:  # Tier 1, or Renown (D-119): by tier.
        return tier_scale(tier, data)
    per_level = _tier_xp(1) * data.rewards.tier_time_growth ** (tier - 1) / LEVELS_PER_TIER
    return plain_xp(level) / per_level


def scaled_xp(amount: int, state: GameState, data: GameData) -> int:
    return round(amount * xp_scale(state, data))


def xp_cap(state: GameState, data: GameData) -> int:
    """The narrator's XP limit a turn grows with the rewards, so a major or milestone grant stays possible."""
    return scaled_xp(data.rewards.xp_per_turn_cap, state, data)


def foe_xp(state: GameState, data: GameData, foe: Foe) -> int:
    """XP for one foe brought down: more above the character's tier, very little below (power_tiers.md)."""
    return threat_xp(state, data, foe.worth, foe.tier)


def threat_xp(state: GameState, data: GameData, threat: str, tier: int) -> int:
    """XP for a foe of this threat. One Tier up, a standard foe pays at least an elite of the character's own
    Tier, since it costs more to beat (D-240)."""
    table = data.rewards
    amount = gap_xp(state, data, table.foe_xp.get(threat, 0), tier)
    least = table.foe_xp_one_up.get(threat)
    if least is None or tier != state.tier + 1 or state.tier > table.foe_xp_one_up_max_tier:
        return amount
    return max(amount, gap_xp(state, data, table.foe_xp[least], state.tier))


def gap_xp(state: GameState, data: GameData, base: int, tier: int) -> int:
    """XP for a task of this tier, a foe or a job: scaled to the character, then by the tiers between them."""
    table = data.rewards
    amount = scaled_xp(base, state, data)
    gap = tier - state.tier
    if gap > 0:
        amount = amount * (100 + gap * table.foe_xp_above_percent) // 100
    for _ in range(-gap):
        amount = amount * table.foe_xp_below_percent // 100
    return amount


def pay_kills(sim: Simulation) -> None:
    """XP for each foe brought down, paid in the exchange it fell, one Ledger line each (D-080 (8)). Paid
    outside the narrator's grants but counted in the turn's XP, so `grant_xp` cannot add a second payment for
    the same fight (D-047, D-080 (7))."""
    state, data = sim.state, sim.rules.data
    if state.fight is None or (state.level == 0 and not state.unwritten):  # Renown XP (D-119).
        return
    for foe in state.fight.foes:
        if foe.hp <= 0 and not foe.xp_paid:
            amount = foe_xp(state, data, foe)
            if not amount:
                continue
            sim.xp_this_turn += amount
            how = "settled" if foe.settled else "beat and spared" if foe.spared else "brought down"
            once = f", {PAID_AS[foe.was]} before your plan" if foe.was else ""  # So the player sees why.
            gain_xp(sim, amount, "foes", f"{how} {foe.name}{once}", foe=foe.id)
            big_deeds.foe_down(sim, foe)


def pay_settled(sim: Simulation, name: str, threat: str, tier: int) -> None:
    """Half of what beating it pays, for a foe with a grudge talked round on one roll (D-189)."""
    state, data = sim.state, sim.rules.data
    amount = threat_xp(state, data, threat, tier) // 2
    if amount and (state.level > 0 or state.unwritten):
        sim.xp_this_turn += amount
        gain_xp(sim, amount, "foes", f"settled with {name}")
        big_deeds.foe_gone(sim, name, threat, tier, settled=True)


def is_person(foe: Foe) -> bool:
    """A foe with no creature or kind named is a person (D-165)."""
    return foe.creature is None and foe.kind is None


def roll_loot(
    sim: Simulation, table_name: str, source: str, affinity: str | None = None, *, near: bool = False
) -> dict[str, Any]:
    """Roll a loot table: each roll pays coin, an item or a shard fragment. Returns what it paid. `near`: it
    lay near a creature, which carries no coin or gear itself (MF11.S5d)."""
    data = sim.rules.data
    table = data.rewards.loot.get(table_name)
    if table is None:
        raise Rejected(f"there is no loot table {table_name}")
    if affinity is not None and affinity not in data.affinities.basic:
        raise Rejected(f"affinity must be a basic affinity, not {affinity}")
    sim.emit("loot_granted", {"source": source, **({"near": True} if near else {})})
    paid: dict[str, Any] = {"coin_cp": 0, "items": [], "fragments": []}
    total = sum(e.weight for e in table.entries)
    for _ in range(table.rolls):
        pick = sim.rng.roll("loot", total)
        entry = next(e for e in _running(table.entries) if pick <= e[0])[1]
        if entry.coin_cp is not None:
            low, high = entry.coin_cp
            amount = scaled(low + sim.rng.roll("loot", high - low + 1) - 1, sim.state, data)
            sim.emit("currency_changed", {"delta_cp": amount, "reason": source})
            paid["coin_cp"] += amount
        elif entry.item is not None:
            sim.emit("item_changed", {"item": entry.item, "quantity": 1, "reason": source})
            paid["items"].append(entry.item)
            if entry.stars or entry.rune or entry.scale_tier:
                item = data.item_of(entry.item)
                assert item
                tier = min(8, sim.state.tier) if entry.scale_tier else 0
                work = equipment.found(sim.state, data, entry.stars, entry.rune, tier)
                if work == equipment.PLAIN:  # Nothing of it is open at this level.
                    continue
                detail = equipment.describe(data, item, work)
                sim.emit(
                    "gear_tuned",
                    {
                        "item": item.id,
                        "index": sim.state.inventory[item.id] - 1,
                        "name": item.name,
                        "work": work.model_dump(),
                        "summary": detail,
                    },
                )
                paid.setdefault("equipment", []).append({"item": item.id, "summary": detail})
        else:
            target = affinity or sim.rng.choose_distinct("loot", _shard_affinities(sim), 1)[0]
            share = table.skill_fragment_percent
            if sim.state.rift is not None:  # Half in rifts, foes' remains included (D-123).
                share = max(share, data.rewards.rift_skill_fragment_percent)
            skill = share and sim.rng.roll("loot", 100) <= share
            sim.emit(
                "shard_gained",
                {
                    "kind": "skill" if skill else "affinity",
                    "target": target,
                    "rarity": "common",
                    "fragment": True,
                },
            )
            paid["fragments"].append(target)
    return paid


def _shard_affinities(sim: Simulation) -> tuple[str, ...]:
    """The affinities a found fragment may be of: the basic ones, and on the affinity ruleset an awake
    rare one that a new character may choose (MP.S2) or that woke in the rite (D-194)."""
    state, data = sim.state, sim.rules.data
    if not on_affinity_rules(state):
        return data.affinities.basic_on(False)
    rules = data.affinity_rules
    born = (a for a, v in state.affinity_start.items() if v >= rules.awake_at)
    open_ = {*rules.choosable_rare, *born}
    return (
        *data.affinities.basic,
        *(a for a in data.affinities.rare if a in state.affinities and a in open_),
    )


def _running(entries: tuple[Any, ...]) -> list[tuple[int, Any]]:
    running, out = 0, []
    for entry in entries:
        running += entry.weight
        out.append((running, entry))
    return out


ROBBED = "robbed"  # On a foe: what it carried was taken while it stood, so its fall leaves nothing (MF16).


def has_loot(data: GameData, foe: Foe) -> bool:
    """Whether this foe would leave anything when it falls: not one more foe (D-170), nor one robbed."""
    return not foe.for_nothing and not foe.own.get(ROBBED) and f"foe:{foe.worth}" in data.rewards.loot


def rob(sim: Simulation, foe: Foe) -> list[dict[str, Any]]:
    """Take now what a foe that stands would leave when it falls; then it leaves nothing (MF16.S10b). What a
    Talent adds for a won fight (Windfall) waits for the win."""
    if not has_loot(sim.rules.data, foe):
        return []
    sim.emit("own_changed", {"key": ROBBED, "to": 1, "foe": foe.id})
    return _search(sim, [foe], won=False)


def victory_loot(sim: Simulation) -> list[dict[str, Any]]:
    """After a won fight, each fallen foe's body is searched: one roll on its threat's table. A settled foe
    leaves no body (D-189)."""
    fight = sim.state.fight
    if fight is None:
        return []
    down = [f for f in fight.foes if f.hp <= 0 and not f.for_nothing and not f.settled]
    return _search(
        sim, [f for f in down if not f.own.get(ROBBED)], robbed=[f for f in down if f.own.get(ROBBED)]
    )


def _search(
    sim: Simulation, fallen: list[Foe], won: bool = True, robbed: Sequence[Foe] = ()
) -> list[dict[str, Any]]:
    """Everything these foes leave. `robbed` have been searched already, and only count for a won fight."""
    data = sim.rules.data
    paid = [
        roll_loot(sim, f"foe:{f.worth}", f.name, near=not is_person(f))
        for f in fallen
        if f"foe:{f.worth}" in data.rewards.loot
    ]
    for foe in fallen:  # A foe kind's own drops (D-118): one, at foe_drop_percent.
        kind = data.foe_of(foe.kind)
        if kind is None or not kind.drops:
            continue
        if sim.rng.roll("loot", 100) <= data.rewards.foe_drop_percent:
            item = sim.rng.choose_distinct("loot", kind.drops, 1)[0]
            sim.emit("item_changed", {"item": item, "quantity": 1, "reason": foe.name})
            paid.append({"coin_cp": 0, "items": [item], "fragments": []})
    paying = [f for f in fallen if f"foe:{f.worth}" in data.rewards.loot]
    first = next(iter([*paying, *robbed]), None) if won else None
    if first is not None:  # Windfall (D-156).
        rolls = talents.extra_loot_rolls(sim.state, data)
        paid += [roll_loot(sim, f"foe:{first.worth}", name) for name in rolls]
    for foe in paying:  # A foe that came back over a grudge is searched once more (MF.S7).
        if foe.grudge:
            paid.append(roll_loot(sim, f"foe:{foe.worth}", foe.name, near=not is_person(foe)))
    chance = data.rewards.elite_shard_percent
    for foe in fallen:  # A fallen elite may leave an Uncommon skill shard (owner's form prof1, D-123).
        if chance and foe.worth == "elite" and sim.rng.roll("loot", 100) <= chance:
            random_skill_shard(sim, foe.affinity, "uncommon", foe.name)
    return paid + _salvage(sim, fallen)


def _salvage(sim: Simulation, fallen: list[Foe]) -> list[dict[str, Any]]:
    """What a crafter can use of each creature brought down, by its tier (D-238); a person leaves no hide or
    bone (MF11.S5d). Rolled last and for nobody else, so no other loot moves."""
    state, data = sim.state, sim.rules.data
    if data.crafts.improve is None or state.profession not in data.professions.crafting:
        return []
    item, paid = data.crafts.improve.salvage, []
    for foe in fallen:
        if sim.rng.roll("loot", 100) <= data.rewards.foe_drop_percent and not is_person(foe):
            n = max(1, foe.tier)
            sim.emit("item_changed", {"item": item, "quantity": n, "reason": foe.name})
            paid.append({"coin_cp": 0, "items": [item] * n, "fragments": []})
    return paid


COINS = ("lgp", "gp", "lsp", "sp", "lcp", "cp")  # Largest first; each is 10 of the next (D-150).


def format_cp(amount: int) -> str:
    """Copper as a player reads it, largest coin first: 1 sp 4 lcp 2 cp (100 cp = 1 sp, D-150)."""
    parts = []
    for place, coin in enumerate(COINS):
        count, amount = divmod(amount, 10 ** (len(COINS) - 1 - place))
        if count:
            parts.append(f"{count} {coin}")
    return " ".join(parts) or "0 cp"
