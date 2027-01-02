"""A fight the character would probably lose, seen before they walk into it (MF22.S15, D-323).

`ahead` reads a call about to be made, the way into a rift's floor or the start of a fight, and has the fight
played on copies (`engine/forecast.py`). It only ever warns: both play paths show the chance and wait for the
player, who may go in all the same (`told` records it, so the same danger is not told twice in a day).
`losing` is the other end of it: a fight under way that goes badly, whose menu then shows a way out.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Any

from pantheon.engine import allies, forecast, rare_field, rare_foes, rifts
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import RiftFloor

LEADS = frozenset({"enter_rift", "descend", "start_fight"})  # The calls that lead into a fight.
WARN = 55  # Chances in 100 to win: with fewer, the player is told first. The guess leans a little high.
_THREATS = ("minion", "standard", "elite")


@dataclass(frozen=True)
class Danger:
    key: str  # What it is about: a floor, or the foes of a fight anywhere else.
    chance: int  # To win, of 100, about.
    above: bool  # A foe is a Tier above the character, or more.
    floor: bool  # It waits on a rift's floor and has not begun.
    beside: tuple[str, ...] = ()  # Who is counted in at the character's side.

    def payload(self) -> dict[str, Any]:
        return asdict(self)


def of_payload(row: dict[str, Any]) -> Danger:
    return Danger(**{**row, "beside": tuple(row["beside"])})


def told(sim: Simulation, danger: Danger, **more: Any) -> None:
    """The player knows of it from now on, for the day."""
    sim.emit("danger_told", {**danger.payload(), "day": sim.state.day, **more})


def was_told(state: GameState, key: str) -> bool:
    return state.dangers_told.get(key) == state.day


def _floor_key(rift: str, floor: int) -> str:
    return f"floor:{rift}:{floor}"


def key_of(state: GameState) -> str:
    """The fight under way, or a rift's floor for a fight on it."""
    if state.rift is not None and not state.rift.story:
        return _floor_key(state.rift.rift, state.rift.floor)
    assert state.fight is not None
    return "fight:" + ",".join(sorted(f"{f.name.casefold()}/{f.tier}/{f.threat}" for f in state.fight.foes))


def _copy(sim: Simulation, state: GameState, seed: int) -> Simulation:
    """The turn so far, on dice of its own."""
    made = Simulation(state, RngStreams.from_seed(seed), sim.rules, sim.turn)
    made.said, made.told, made.prose = sim.said, [*sim.told], sim.prose
    made.state.xp = -(10**9)  # No level comes in the middle of it.
    return made


def _floor_fight(state: GameState, sim: Simulation, floor: RiftFloor) -> dict[str, Any]:
    """The hardest fight the floor's foes give, hardest kind first, with every friend there who would join."""
    data = sim.rules.data
    kinds = [k for f in floor.foes if (k := data.foe_of(f)) is not None]
    kinds.sort(key=lambda k: (k.tier, _THREATS.index(k.threat)), reverse=True)
    come = [kinds[n % len(kinds)] for n in range(floor.group or 1)]
    return {
        "foes": [
            {"name": f"Foe {n}", "tier": k.tier, "threat": k.threat, "kind": k.id}
            for n, k in enumerate(come, 1)
        ],
        "beside": [{"name": p.name} for p in allies.would_join(state, data, sim.turn)],
        "indoors": True,
        "reason": "what waits there",
    }


def ahead(
    sim: Simulation, name: str, args: dict[str, Any], known: dict[str, int] | None = None
) -> Danger | None:
    """The danger this call leads into, when the player should hear of it first. None when the fight is theirs
    to win, when they were told today, or when the engine would refuse the call anyway. `known` keeps the
    chances already found this turn, since a step is tried more than once."""
    from pantheon.engine.tools import apply_tool  # It reads `losing`.

    state = sim.state
    if name not in LEADS or state.fight is not None or state.in_trial or state.downed or state.dead:
        return None
    calls = [(name, args)]
    look = _copy(sim, state, 0)
    if not apply_tool(look, name, args).accepted:
        return None
    if name != "start_fight":
        found = rifts.current(look.state, sim.rules.data)
        if found is None or look.state.in_story_rift:
            return None
        rift, floor = found
        if not floor.foes or rifts.is_clear(look.state, rift, floor.n):
            return None
        calls.append(("start_fight", _floor_fight(look.state, sim, floor)))
        if not apply_tool(look, *calls[-1]).accepted:
            return None
    fight = look.state.fight
    assert fight is not None
    key = key_of(look.state)
    if was_told(state, key):
        return None
    beside = tuple(a.name for a in fight.beside)
    mark = f"{key}|{sorted((f.threat, f.tier) for f in fight.foes)}|{sorted(beside)}"
    known = known if known is not None else {}

    def opens(state: GameState, seed: int) -> Simulation:
        made = _copy(sim, state, seed)
        for call in calls:
            apply_tool(made, *call)
        made.said = ""  # What the player typed began it, and is no move in it.
        return made

    if mark not in known:
        known[mark] = forecast.chance(state, sim.rules, opens)
    if known[mark] >= WARN:
        return None
    above = any(f.tier > state.tier for f in fight.foes)
    return Danger(key, known[mark], above, name != "start_fight", beside)


def losing(state: GameState) -> bool:
    """A fight that goes badly, while the character can still act: little HP left against foes who have the
    more of theirs, or sooner when the player was told that they would probably lose it."""
    fight = state.fight
    if fight is None or fight.trial or state.downed or state.dead or not fight.foes:
        return False
    mine = state.hp / state.max_hp
    theirs = sum(max(0, f.hp) for f in fight.foes) / sum(f.max_hp for f in fight.foes)
    low = 2 / 3 if was_told(state, key_of(state)) else 1 / 3
    return mine <= low and mine < theirs


def ways_out(state: GameState) -> Sequence[str]:
    """The moves that could end it now. One Law may ban running; nobody listens while time stands still."""
    if rare_foes.holds(state):
        return ("settle",)
    return ("flee",) if rare_field.still(state) else ("flee", "settle")
