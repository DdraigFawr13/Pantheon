"""Rifts (M3.5, D-116): entering, floors in order, clearing a floor, leaving. Content is `rifts.yaml` and
`foes.yaml`; the engine runs without them until the canon batch lands.

A floor counts as cleared for the rift's `refill_days`; after that its foes are back and it must be cleared
again before the character goes deeper. While it is clear its guardian stays beaten, however often the
character leaves and comes back (D-237). Nobody rests inside a rift (`world/power_tiers.md`, Rest)."""

from __future__ import annotations

import re
from typing import Any, Literal

from pantheon.engine import affinity, big_deeds, gear, jobs, rare, small_rifts, vows
from pantheon.engine.checks import Outcome
from pantheon.engine.loot import roll_loot, scaled_xp
from pantheon.engine.progression import gain_xp, grant_title, random_skill_shard
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation, change_standing
from pantheon.world.schemas import GameData, Rift, RiftFloor

FLOOR_LOOT = "rift_floor"  # The loot table a cleared floor rolls, if rewards.yaml has one.
CORE_LOOT = "rift_core"  # The loot table a closed core rolls, if rewards.yaml has one.


def _rift_of(state: GameState, data: GameData, rift_id: str) -> Rift | None:
    """A rift from canon, an open small one from the save (MF.S4), or a loop story's own (D-264)."""
    small = small_rifts.find(state, rift_id)
    return small.rift if small is not None else data.rift_of(rift_id) or _of_story(data, rift_id)


def _of_story(data: GameData, story: str) -> Rift | None:
    """The rift a loop story plays in (MF11.S9b, D-264): one floor with the story's id, no foes, no core."""
    arc = data.arc_of(story)
    if arc is None or arc.loop is None:
        return None
    inside = arc.loop.rift
    floor = RiftFloor(n=1, tier=inside.tier, name=inside.name, text=inside.text, foes=())
    return Rift(id=arc.id, name=inside.name, place=arc.loop.place, floors=(floor,))


def _no_floors(state: GameState) -> None:
    if state.in_story_rift:
        raise Rejected("in here there is nothing to clear, no way further down and no core: play its story")


def current(state: GameState, data: GameData) -> tuple[Rift, RiftFloor] | None:
    """The rift and floor the character is on, or None outside a rift."""
    if state.rift is None:
        return None
    rift = _rift_of(state, data, state.rift.rift)
    floor = rift.floor(state.rift.floor) if rift else None
    return (rift, floor) if rift and floor else None


def floor_of(state: GameState, data: GameData, rift_id: str, n: int) -> RiftFloor | None:
    """A floor of any rift the save knows, by its number."""
    rift = _rift_of(state, data, rift_id)
    return rift.floor(n) if rift is not None else None


def is_clear(state: GameState, rift: Rift, n: int) -> bool:
    """A floor cleared fewer than `refill_days` ago is still clear."""
    day = state.rift_cleared.get(rift.id, {}).get(n)
    return day is not None and state.day - day < rift.refill_days


def beaten(state: GameState, data: GameData) -> bool:
    """Whether this floor's fight counts as won: on this visit, or on an earlier one while the floor is
    still clear (D-237). Read from the day it was cleared, so a save from before D-237 has it too."""
    found = current(state, data)
    if found is None or state.rift is None:
        return False
    rift, floor = found
    return state.rift.won or is_clear(state, rift, floor.n)


def _here(sim: Simulation) -> tuple[Rift, RiftFloor]:
    if sim.state.fight is not None:
        raise Rejected("the fight must end first")
    found = current(sim.state, sim.rules.data)
    if found is None:
        raise Rejected("the character is not inside a rift")
    return found


def _floor_payload(rift: Rift, floor: RiftFloor) -> dict[str, Any]:
    return {"rift": rift.id, "floor": floor.n, "name": floor.name, "tier": floor.tier}


def enter(sim: Simulation, rift_id: str, reason: str) -> dict[str, Any]:
    state, data = sim.state, sim.rules.data
    wanted = rift_id.strip().lower()
    own = _of_story(data, state.story.id) if state.story is not None else None
    known = [*data.rifts, *(r.rift for r in state.small_rifts), *([own] if own is not None else [])]
    rift = next((r for r in known if r.id == wanted), None) or next(
        (r for r in known if r.name.lower() == wanted), None
    )
    if rift is None:
        ids = ", ".join(r.id for r in known) or "none yet"
        raise Rejected(
            f"there is no rift {rift_id}; one of: {ids}. A rift the story names that is not listed has no "
            "floors to go down: play finding or marking it as a scene with a request_check"
        )
    if state.fight is not None:
        raise Rejected("the fight must end first")
    if state.rift is not None:
        raise Rejected("the character is already inside a rift")
    if rift.id in state.closed_rifts:
        raise Rejected(f"{rift.name} is closed for good")
    if state.place != rift.place:
        raise Rejected(f"{rift.name} is entered at its own place; travel_to {rift.place} first")
    story = {"story": True} if rift is own else {}
    arc, loop = data.arc_of(rift.id), state.story.loop if state.story is not None else None
    if story and arc is not None and arc.loop is not None and loop and loop.used_up(arc.loop.passes):
        raise Rejected(f"{rift.name} takes nobody in again")
    sim.emit("rift_entered", {**_floor_payload(rift, rift.floors[0]), **story, "reason": reason})
    return _floor_payload(rift, rift.floors[0])


def descend(sim: Simulation, reason: str) -> dict[str, Any]:
    rift, floor = _here(sim)
    _no_floors(sim.state)
    if not is_clear(sim.state, rift, floor.n):
        raise Rejected(f"floor {floor.n} is not clear; win its fight and clear_floor first")
    below = rift.floor(floor.n + 1)
    if below is None:
        raise Rejected(f"floor {floor.n} is the deepest floor of {rift.name}")
    sim.emit("rift_descended", {**_floor_payload(rift, below), "reason": reason})
    return _floor_payload(rift, below)


def clear_floor(sim: Simulation, reason: str) -> dict[str, Any]:
    """A floor whose fight was won is cleared once: floor XP, and a loot roll if the table exists."""
    state, data = sim.state, sim.rules.data
    rift, floor = _here(sim)
    _no_floors(sim.state)
    assert state.rift is not None
    if is_clear(state, rift, floor.n):
        raise Rejected(f"floor {floor.n} is already clear")
    if not state.rift.won:
        raise Rejected(f"no fight has been won on floor {floor.n} yet")
    last = state.rift_cleared.get(rift.id, {}).get(floor.n)
    if last is not None and state.rift.won_day is not None and state.rift.won_day <= last:
        raise Rejected(f"floor {floor.n} has filled again; win a new fight on it first")  # One pay per win.
    sim.emit("rift_floor_cleared", {**_floor_payload(rift, floor), "day": state.day, "reason": reason})
    affinity.rift_floor(sim, rift.affinity)  # The affinity ruleset only (MA.S5).
    paid: dict[str, Any] = gear.find(sim, floor.name)  # Before the XP: a step due only after it waits.
    if state.level > 0 or state.unwritten:  # The Unwritten earn Renown XP (D-119).
        amount = scaled_xp(data.rewards.xp[rift.floor_xp], state, data)
        gain_xp(sim, amount, rift.floor_xp, f"cleared {rift.name} floor {floor.n}")
        paid["xp"] = amount
    big_deeds.floor_cleared(sim, f"{rift.name}, floor {floor.n}")
    table = small_rifts.FLOOR_LOOT if small_rifts.find(state, rift.id) else FLOOR_LOOT
    if table in data.rewards.loot:
        paid["loot"] = roll_loot(sim, table, floor.name, rift.affinity)
    return {**_floor_payload(rift, floor), **paid}


def leave(sim: Simulation, reason: str) -> dict[str, Any]:
    rift, floor = _here(sim)
    sim.emit("rift_left", {"rift": rift.id, "from_floor": floor.n, "reason": reason})
    return {"rift": rift.id, "left_from": floor.n}


def close_core(sim: Simulation, reason: str) -> dict[str, Any]:
    """Destroy the core (D-118): on the deepest floor, after its guardian falls and a check this turn passes.

    Emits `rift_closed` (+1 to `flags.rifts_closed`), grants the rift's title, moves the core's Standing,
    rolls the core's loot and takes the character out: the rift is closed for good."""
    state, data = sim.state, sim.rules.data
    rift, floor = _here(sim)
    _no_floors(sim.state)
    small = small_rifts.find(state, rift.id)
    if rift.core is None and small is None:
        raise Rejected(f"{rift.name} has no core to destroy")
    if floor.n != rift.floors[-1].n:
        raise Rejected(f"the core is on floor {rift.floors[-1].n}")
    if not beaten(state, data):
        raise Rejected("the core's guardian still stands; win the fight on this floor first")
    if not any(o is not Outcome.FAILURE for o in sim.checks.values()):
        raise Rejected("destroying the core takes a check that did not fail this turn")
    if small is not None:
        paid_small = {**small_rifts.close(sim, small, reason), **_core_xp(sim, rift, "small")}
        rare.find(sim, "small_core")
        jobs.rift_closed(sim, rift.id)
        vows.rift_closed(sim, rift)
        sim.emit("rift_left", {"rift": rift.id, "from_floor": floor.n, "reason": "the rift closes"})
        return paid_small
    assert rift.core is not None
    sim.emit("rift_closed", {"rift": rift.id, "name": rift.name, "reason": reason})
    sim.emit("flag_set", {"key": "rifts_closed", "value": int(state.flags.get("rifts_closed", 0)) + 1})
    if rift.core.title not in state.titles:
        grant_title(sim, rift.core.title, f"record:{rift.id}")  # The Ledger records the clear.
    table = data.rewards.standing
    for entity, change in rift.core.standing.items():
        delta = table[change[1:]] * (1 if change[0] == "+" else -1)
        change_standing(sim, entity, delta, f"{rift.name} closed")
    for item in rift.core.items:
        sim.emit("item_changed", {"item": item, "quantity": 1, "reason": f"{rift.name}'s core"})
    paid = (
        roll_loot(sim, CORE_LOOT, f"{rift.name}'s core", rift.affinity)
        if CORE_LOOT in data.rewards.loot
        else {}
    )
    rarity = data.rewards.core_shard_rarity
    shard = random_skill_shard(sim, rift.affinity, rarity, f"{rift.name}'s core") if rarity else None
    rare.find(sim, "core")
    xp = _core_xp(sim, rift, "written")
    vows.rift_closed(sim, rift)
    sim.emit("rift_left", {"rift": rift.id, "from_floor": floor.n, "reason": "the rift closes"})
    return {
        "rift": rift.id,
        "closed": True,
        **xp,
        "title": rift.core.title,
        **({"loot": paid} if paid else {}),
        **({"shard": shard} if shard else {}),
    }


def _core_xp(sim: Simulation, rift: Rift, size: Literal["small", "written"]) -> dict[str, Any]:
    """XP for closing a rift (D-226), sized like its floors: by the character's level, not the rift's tier."""
    state, data = sim.state, sim.rules.data
    kind = data.rewards.core_xp.get(size)
    if kind is None or (state.level == 0 and not state.unwritten):
        return {}
    amount = scaled_xp(data.rewards.xp[kind], state, data)
    sim.xp_this_turn += amount
    gain_xp(sim, amount, kind, f"closed {rift.name}")
    return {"xp": amount}


def foe_words(data: GameData, floor: RiftFloor) -> str:
    """A floor's foes as `start_fight` takes them: each kind with its Tier and threat, and how many come."""
    kinds = [k for f in floor.foes if (k := data.foe_of(f)) is not None]
    listed = ", ".join(f"{k.id} ({k.name}, Tier {k.tier} {k.threat})" for k in kinds)
    return f"{floor.group} at a time, each one of: {listed}" if floor.group is not None else listed


def lines(state: GameState, data: GameData) -> list[str]:
    """The foes of the floors the character may be on this turn, for the narrator: `enter_rift` or `descend`
    and `start_fight` often go in one reply (D-225)."""
    found = current(state, data)
    if found is None:
        near = [r for r in (*data.rifts, *(s.rift for s in state.small_rifts)) if r.place == state.place]
        floors = [(r, r.floors[0]) for r in near if r.id not in state.closed_rifts]
    else:
        rift, floor = found
        floors = [(rift, f) for f in (floor, rift.floor(floor.n + 1)) if f is not None]
    if not any(f.foes for _, f in floors):
        return []
    return [
        "The only foes a rift's floor has (start_fight with kind; put no other in the story there, and never "
        "settle a rift's last guardian):",
        *(
            f"- {r.name} ({len(r.floors)} floors), floor {f.n}: {foe_words(data, f)}."
            + (" Still clear: its foes are beaten." if is_clear(state, r, f.n) else "")
            for r, f in floors
            if f.foes
        ),
    ]


def check_foes(state: GameState, data: GameData, kinds: list[str | None]) -> None:
    """Inside a rift every foe is a kind from the floor's list (D-116), and every fight there is the floor's
    group size (D-134). A story's own rift has rules of its own (`engine/story_loop.py`)."""
    found = current(state, data)
    if found is None or state.in_story_rift:
        return
    rift, floor = found
    if floor.group is not None and len(kinds) != floor.group:
        raise Rejected(f"on {rift.name} floor {floor.n} the foes come {foe_words(data, floor)}")
    for kind in kinds:
        if kind not in floor.foes:
            raise Rejected(
                f"on {rift.name} floor {floor.n} the foes are kinds from: {foe_words(data, floor)}"
            )


def no_rest(state: GameState, what: str) -> None:
    if state.rift is not None:
        raise Rejected(f"nobody can {what} inside a rift; leave_rift first")


# Words of a move that may be a night's sleep. Whether it is one, the narrator reads.
_NIGHT = re.compile(
    r"\b(?:sleep(?:s|ing)?|asleep|nap|doze|bed(?:roll|ding)?|camp|lie down|turn in|full rest|nights?"
    r"|rest(?! of\b)|(?:un)?till? (?:the )?(?:morning|dawn))\b",
    re.IGNORECASE,
)


def night_line(state: GameState, said: str) -> str:
    """For the narrator, when the player's move may be a night inside a rift (D-266): they hear before it that
    it gives no rest. Empty in the scene that ends the rift's own story, where sleep works (MF11.S16)."""
    if state.rift is None or state.fight is not None or not _NIGHT.search(said):
        return ""
    if state.rift.story and state.story_closing == state.rift.rift:
        return ""
    return (
        "[If the player's move is to sleep or rest here: nobody gets a rest inside a rift, so it would give "
        "back no HP, mana or stamina, and nothing that waits for a full rest. They hear that before the "
        "night, not after. Let the scene say it plainly while the character settles down, stop before they "
        "sleep, and leave both ways open: to sleep here all the same, or to go out first. Only when the last "
        "scene has said it already, or their own words show that they know, tell the night, with "
        "advance_time in hours.]"
    )
