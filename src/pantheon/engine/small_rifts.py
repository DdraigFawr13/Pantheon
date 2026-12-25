"""Small rifts the engine opens, grows and closes (MF.S4, D-166).

One is dealt from a written theme (`world/jobs/`) and kept whole in the save, so later canon never changes a
rift the character has seen. It is entered, fought through and left by the same rules as any rift
(`engine/rifts.py`). Every number is in `world/data/jobs.yaml`. Randomness is the `jobs` stream, except what a
closed rift pays, which is the `loot` stream's like other loot.
"""

from __future__ import annotations

from typing import Any

from pantheon.engine.calendar import SEASON_DAYS, clock_value, counted_days, date_of, format_date
from pantheon.engine.loot import roll_loot
from pantheon.engine.progression import random_skill_shard
from pantheon.engine.state import GameState, SmallRift
from pantheon.engine.timeline import Simulation
from pantheon.engine.turns_up import foes_in, from_level
from pantheon.world.schemas import (
    FloorPiece,
    FoeGroup,
    GameData,
    JobRules,
    Rift,
    RiftFloor,
    RiftTheme,
    SmallRiftFights,
)

FLOOR_LOOT = "small_rift_floor"
CORE_LOOT = "small_rift_core"


def find(state: GameState, rift_id: str | None) -> SmallRift | None:
    return next((r for r in state.small_rifts if r.rift.id == rift_id), None)


def fill(text: str, said: dict[str, str]) -> str:
    """A template's text with its names put in: "The Long Wall" is "the Long Wall" inside a sentence."""
    lower = {k: "the " + v.removeprefix("The ") if v.startswith("The ") else v for k, v in said.items()}
    done = text.format(**lower)
    return done[0].upper() + done[1:] if text.startswith("{") else done


def refresh(sim: Simulation, town: str | None) -> None:
    """After every commit: rifts left alone grow, and in a town the news of a new one may come."""
    state, rules = sim.state, sim.rules.data.jobs
    if rules is None or not sim.rules.data.rift_themes:
        return
    for small in list(state.small_rifts):
        while state.day - small.stirred >= rules.rifts.grow_days and not _inside(state, small):
            _stir(sim, rules, small)
    room = len(state.small_rifts) < rules.rifts.max_open
    if town is not None and room and state.day >= max(state.next_rift_day, rules.rifts.first_day):
        _open(sim, rules, town)


def _inside(state: GameState, small: SmallRift) -> bool:
    return state.rift is not None and state.rift.rift == small.rift.id


def _between(sim: Simulation, span: tuple[int, int]) -> int:
    return span[0] - 1 + sim.rng.roll("jobs", span[1] - span[0] + 1)


def _pick(sim: Simulation, options: tuple[str, ...]) -> str:
    return sim.rng.choose_distinct("jobs", options, 1)[0]


def _theme(data: GameData, theme_id: str) -> RiftTheme:
    return next(t for t in data.rift_themes if t.id == theme_id)


def _open(sim: Simulation, rules: JobRules, town_id: str) -> None:
    state, data, terms = sim.state, sim.rules.data, rules.rifts
    open_themes = {r.theme for r in state.small_rifts}
    theme = _theme(data, _pick(sim, tuple(t.id for t in data.rift_themes if t.id not in open_themes)))
    tier = min(max(1, state.tier), terms.max_tier)
    hard = sim.rng.roll("jobs", 100) <= terms.hard_percent
    rank = rules.rank_of(tier, hard).id
    count = _between(sim, terms.floors)
    pieces = {p.name: p for p in theme.floors}
    fights = from_level(terms.fights, state.level)
    guardian = fights.hard_guardian if hard else fights.guardian
    names = sim.rng.choose_distinct("jobs", tuple(pieces), count)
    floors = [
        _floor(data, theme, pieces[name], n, tier, guardian if n == count else _ordinary(sim, fights))
        for n, name in enumerate(names, start=1)
    ]
    town = data.regions.place_of(town_id)
    assert town is not None
    region = data.regions.region_of(town.region)
    rift_id, name = f"small_rift_{state.rifts_opened + 1}", _free_name(sim, theme)
    rift = Rift(
        id=rift_id,
        name=name,
        place=rift_id,
        affinity=theme.affinity,
        floor_xp=terms.floor_xp,
        refill_days=terms.refill_days,
        floors=tuple(floors),
    )
    small = SmallRift(
        rift=rift,
        rank=rank,
        theme=theme.id,
        region=town.region,
        town=town.name,
        opened=state.day,
        stirred=state.day,
        level=state.level,
    )
    sim.emit(
        "rift_opened",
        {
            "small_rift": small.model_dump(mode="json"),
            "next_rift_day": state.day + _between(sim, terms.gap_days),
        },
    )
    sim.emit(
        "location_introduced",
        {
            "id": rift_id,
            "name": name,
            "region": town.region,
            "region_name": region.name if region else town.region,
            "description": fill(f"{theme.text} A rank {rank} rift, near {{town}}.", {"town": town.name}),
            "turn": sim.turn,
        },
    )
    sim.emit("rumour_recorded", {"text": fill(theme.rumour_opened, {"name": name, "town": town.name})})


def _free_name(sim: Simulation, theme: RiftTheme) -> str:
    """A name the map does not hold yet; once a theme's are all used, one of them dated."""
    known = {p.name for p in sim.state.locations}
    free = tuple(n for n in theme.names if n not in known)
    return _pick(sim, free) if free else f"{_pick(sim, theme.names)} of {format_date(date_of(sim.state.day))}"


def _ordinary(sim: Simulation, fights: SmallRiftFights) -> FoeGroup:
    """The foes of a floor above the guardian's."""
    return fights.floors[int(_pick(sim, tuple(str(n) for n in range(len(fights.floors)))))]


def _floor(
    data: GameData, theme: RiftTheme, piece: FloorPiece, n: int, rift_tier: int, group: FoeGroup
) -> RiftFloor:
    """One floor of a rift of this tier, with these foes, all of one threat."""
    [(threat, tier, count)] = foes_in(group, rift_tier)
    kinds = tuple(
        f for f in theme.foes for k in [data.foe_of(f)] if k and (k.tier, k.threat) == (tier, threat)
    )
    return RiftFloor(
        n=n,
        tier=tier,
        name=piece.name,
        text=piece.text,
        feature=piece.feature,
        foes=kinds,
        group=count,
    )


def _stir(sim: Simulation, rules: JobRules, small: SmallRift) -> None:
    """A rift left alone for `grow_days`: it grows a floor above its guardian's; fully grown, it feeds its
    clock instead, at most once a season over all small rifts."""
    state, data, terms = sim.state, sim.rules.data, rules.rifts
    theme = _theme(data, small.theme)
    day = small.stirred + terms.grow_days
    payload: dict[str, Any] = {"rift": small.rift.id, "name": small.rift.name, "day": day}
    said = {"name": small.rift.name, "town": small.town}
    floors = small.rift.floors
    if small.grown < terms.grows and len(floors) < terms.max_floors:
        used = {f.name for f in floors}
        piece = _pick(sim, tuple(p.name for p in theme.floors if p.name not in used))
        found = next(p for p in theme.floors if p.name == piece)
        foes = _ordinary(sim, from_level(terms.fights, small.level))
        new = _floor(data, theme, found, len(floors), rules.rank(small.rank).tier, foes)
        grown = [*floors[:-1], new, floors[-1].model_copy(update={"n": len(floors) + 1})]
        sim.emit("rift_stirred", {**payload, "floors": [f.model_dump(mode="json") for f in grown]})
        sim.emit("rumour_recorded", {"text": fill(theme.rumour_grown, said)})
        return
    clock = next(c for c in data.clocks if c.id == terms.clock)
    today, value = counted_days(state.day), clock_value(state, data, clock.id)
    if value >= clock.segments or (state.rift_fed is not None and today - state.rift_fed < SEASON_DAYS):
        sim.emit("rift_stirred", payload)
        return
    sim.emit("rift_stirred", {**payload, "counted_day": today})
    sim.emit(
        "clock_advanced",
        {
            "clock": clock.id,
            "name": clock.name,
            "was": value,
            "value": value + 1,
            "segments": clock.segments,
            "neglected": True,
            "filled": value + 1 == clock.segments,
        },
    )
    sim.emit("rumour_recorded", {"text": fill(theme.rumour_feeds, said)})


def engage_clock(sim: Simulation, rules: JobRules, reason: str) -> None:
    """Closing a small rift holds its clock back, once a day like any deed."""
    state, data = sim.state, sim.rules.data
    clock = next(c for c in data.clocks if c.id == rules.rifts.clock)
    today = counted_days(state.day)
    if clock_value(state, data, clock.id) < clock.segments and state.clocks_engaged.get(clock.id) != today:
        sim.emit("clock_engaged", {"clock": clock.id, "counted_day": today, "reason": reason})


def close(sim: Simulation, small: SmallRift, reason: str) -> dict[str, Any]:
    """Destroy a small rift's core: coin and fragments, sometimes a rarer find, and no title (D-166 (5), (7)).
    It does not raise `flags.rifts_closed`, which canon's secrets read."""
    state, data, rift = sim.state, sim.rules.data, small.rift
    rules = data.jobs
    assert rules is not None
    sim.emit(
        "rift_closed",
        {
            "rift": rift.id,
            "name": rift.name,
            "rank": small.rank,
            "reason": reason,
            "next_rift_day": state.day + _between(sim, rules.rifts.gap_days),
        },
    )
    engage_clock(sim, rules, f"{rift.name} closed")
    theme = _theme(data, small.theme)
    sim.emit("rumour_recorded", {"text": fill(theme.rumour_closed, {"name": rift.name, "town": small.town})})
    paid = roll_loot(sim, CORE_LOOT, f"{rift.name}'s core", rift.affinity)
    found = _rare_find(sim, rules, small)
    return {"rift": rift.id, "closed": True, "rank": small.rank, "loot": paid, **found}


def _rare_find(sim: Simulation, rules: JobRules, small: SmallRift) -> dict[str, Any]:
    odds = rules.rifts.finds.get(small.rank)
    if odds is None:
        return {}
    roll = sim.rng.roll("loot", 100)
    rare, very_rare = rules.rifts.find_rarities[rules.rank(small.rank).tier]
    if roll > odds.very_rare + odds.rare:
        return {}
    rarity = very_rare if roll <= odds.very_rare else rare
    shard = random_skill_shard(sim, small.rift.affinity, rarity, f"{small.rift.name}'s core")
    return {"shard": shard, "shard_rarity": rarity} if shard else {}


def lines(state: GameState) -> list[str]:
    """The open small rifts, for the narrator."""
    if not state.small_rifts:
        return []
    return [
        "Small rifts open now (the engine opens and closes them; travel_to the id, then enter_rift with it):",
        *(
            f"- {r.rift.id}: {r.rift.name}, rank {r.rank}, near {r.town}, {len(r.rift.floors)} floors"
            for r in state.small_rifts
        ),
    ]
