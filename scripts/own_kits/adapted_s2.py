"""The new plays of MF7.S2, Flame to Beast (D-216, docs/specs/pathfinder.md). Animal Gift does nothing in a
fight, so it has no kit."""

from __future__ import annotations

from collections.abc import Callable

from kit_base import Kit, Move, first, guard, heavy, hit, plain, step

from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool

type Policy = Callable[[Simulation, str, str], list[Move]]


def _aimed(sim: Simulation, move: Move) -> Move:
    """The move at the worst foe about to attack: one that shows a heavy blow, if any does."""
    assert sim.state.fight is not None
    showing = [f for f in sim.state.fight.reachable if f.intent == "heavy"]
    return {**move, "target": (showing or [first(sim)])[0].id}


def _smoke(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    burning = next((f for f in fight.reachable if f.conditions.get("burning", 0)), None)
    dim = any(f.conditions.get("blinded", 0) for f in fight.reachable)
    burst = [{**hit(sim, stat, "smoke_burst"), "target": burning.id}] if burning and not dim else []
    if mode == "offense":
        return [hit(sim, stat, "tinderline")]
    if mode == "defend":
        return [*burst, guard(stat, "ember_mantle")]
    coming = len(fight.reachable) > 1 or heavy(sim)
    ward = [guard(stat, "ember_mantle")] if heavy(sim) else []
    return [*(burst if coming else []), *ward, hit(sim, stat, "tinderline")]


def _opening(skill: str, attack: str, ward: str | None = None) -> Policy:
    """`skill` at the worst foe whenever it is ready, `attack` between, and the ward for a heavy blow."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        play = _aimed(sim, hit(sim, stat, skill))
        warding = [guard(stat, ward)] if ward else []
        if mode == "offense":
            return [hit(sim, stat, attack)]
        if mode == "defend":
            return [play, *warding]
        return [play, *(warding if heavy(sim) else []), hit(sim, stat, attack)]

    return moves


def _snow(sim: Simulation, stat: str, mode: str) -> list[Move]:
    ball = _aimed(sim, {"move": "flee", "stat": stat, "skill": "y_snowball"})  # A move on the affinity rules.
    if mode == "defend" or (mode == "fight" and heavy(sim)):
        return [ball, guard(stat, "frost_shell")]
    return [hit(sim, stat, "rime_dart")]


def _cloud(hides: bool) -> Policy:
    """The cloud goes up at once. `hides`: only wards and guards while it is up; else those for a heavy blow
    and on a turn that ends with lightning, and attacks between."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        fight = sim.state.fight
        assert fight is not None
        call = {**step(sim, stat, "call_lightning"), "target": first(sim).id}
        left = fight.own.get("storm_cloud", -1) - fight.exchange + 1
        rule = next(e.params for e in sim.rules.data.effects if e.id == "own_mf7_call_lightning")
        waits = left > 0 and (hides or (rule["turns"] - left + 1) % rule["every"] == 0)
        wards: list[Move] = [guard(stat, "static_skin"), {"move": "guard", "stat": stat}]
        if mode == "defend" or waits or (mode == "fight" and heavy(sim)):
            return [call, *wards]
        return [call, hit(sim, stat, "spark_bolt")]

    return moves


def _stone(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if mode == "defend" or (mode == "fight" and heavy(sim)):
        return [step(sim, stat, "step_into_stone"), guard(stat, "granite_hide")]
    return [hit(sim, stat, "rock_fist")]


def _razor(sim: Simulation, stat: str, mode: str) -> list[Move]:
    ward = guard(stat, "iron_skin")
    if mode == "defend":
        return [ward]
    return [
        guard(stat, "razor_edge"),
        *([ward] if mode == "fight" and heavy(sim) else []),
        hit(sim, stat, "tempered_edge"),
    ]


def _berries(a_fight: int) -> Policy:
    """A berry, on top of the move, whenever it would heal in full, and `a_fight` of the three at most."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        left = sim.state.skill_notes.get("healing_berries", {}).get("berries", 0)
        if sim.state.wounds * 100 >= sim.state.max_hp * 6 and int(left) > 3 - a_fight:
            use = {"skill": "healing_berries", "purpose": "use", "target": "self"}
            apply_tool(sim, "cast", {**use, "stat": stat, "challenge_tier": 1})
        if mode == "defend" or (mode == "fight" and heavy(sim)):
            return [guard(stat, "barkskin")]
        return [hit(sim, stat, "thorn_spray")]

    return moves


KITS = (
    Kit("Smoke Burst, without it", "flame", ("tinderline", "ember_mantle"),
        plain("tinderline", "ember_mantle"),
        "Spreading Flame, and Ember Mantle for a heavy blow; shown to compare", aside=True),
    Kit("Smoke Burst", "flame", ("tinderline", "ember_mantle", "smoke_burst"), _smoke,
        "Spreading Flame to burn, Smoke Burst on a burning foe while others stand or a heavy blow comes, "
        "Ember Mantle for a heavy blow", path=True, against="Smoke Burst, without it"),
    Kit("Slow Down", "frost", ("rime_dart", "frost_shell", "slow_down"),
        _opening("slow_down", "rime_dart", "frost_shell"),
        "Slow Down whenever it is ready, on a foe about to land a heavy blow first, Icicle between, and "
        "Frost Shell for a heavy blow", path=True),
    Kit("Snowball", "frost", ("rime_dart", "frost_shell", "y_snowball"), _snow,
        "Snowball for a foe's heavy blow, then Frost Shell, and Icicle between", path=True),
    Kit("Water Ball", "tide", ("water_lash", "tideward", "water_ball"), _opening("water_ball", "water_lash"),
        "Water Ball whenever it is ready, and Water Lash; Ebb is not used", path=True),
    Kit("Call Lightning", "storm", ("spark_bolt", "static_skin", "call_lightning"), _cloud(hides=False),
        "Call Lightning at once, Static Skin for a heavy blow and on the turns that end with lightning, "
        "Static Dart between",
        stat="agility", path=True),
    Kit("Call Lightning, hiding", "storm", ("spark_bolt", "static_skin", "call_lightning"),
        _cloud(hides=True),
        "Call Lightning at once, only wards and guards while it lasts, then Static Dart",
        stat="agility", path=True),
    Kit("Lift and Drop", "wind", ("hard_gust", "lift_and_drop"), _opening("lift_and_drop", "hard_gust"),
        "Lift and Drop whenever it is ready, on a foe about to land a heavy blow first, and Shove",
        stat="agility", path=True),
    Kit("Step into Stone", "stone", ("rock_fist", "granite_hide", "step_into_stone"), _stone,
        "Step into Stone for the first heavy blow, then Granite Hide, and Rock Fist", stat="vigor",
        path=True),
    Kit("Razor Edge", "iron", ("tempered_edge", "iron_skin", "razor_edge"), _razor,
        "Razor Edge at once, Iron Skin for a heavy blow, and Tempered Edge", stat="vigor", path=True),
    Kit("Healing Berries", "growth", ("thorn_spray", "barkskin", "healing_berries"), _berries(1),
        "Thorn Spray, Barkskin for a heavy blow, and one berry a fight, as three must last until a full rest",
        stat="presence", path=True, rested=True),
    Kit("Healing Berries, all in one fight", "growth", ("thorn_spray", "barkskin", "healing_berries"),
        _berries(3), "The same with all three berries eaten in every fight; shown to compare",
        stat="presence", rested=True, aside=True),
)  # fmt: skip
