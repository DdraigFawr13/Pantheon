"""The affinity play types' own balance report (docs/specs/play-types.md, "What it means for balance"; D-180).

The class grading never sees a skill that belongs to no class, so each play type is played here as a kit: a
level-5 character on the affinity ruleset with the kit's skills at rank 1 and no armour, and a policy written
for it. The measures and fights are `balance_sim.py`'s own. A kit fails under `FLOOR` wins in any fight, or if
it beats its affinity's "today" row in none of the seven columns; a score over twice a class bar is listed.
Run: `uv run python scripts/balance_sim.py --kits --runs 200 --date 2026-12-22 --jobs 4`.
"""

from __future__ import annotations

import statistics
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from typing import Any

import balance_sim as bench

from pantheon.engine import effects
from pantheon.engine.combat import is_held
from pantheon.engine.commands import CharacterChoices, choose_profession, create_character
from pantheon.engine.progression import level_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import STATS, Foe, GameState
from pantheon.engine.timeline import Rules, Simulation

Move = dict[str, Any]
FIGHTS = ("standard", "minions", "elite")
SCORES = ("offense", "defense", "control", "sustain")
COLUMNS = (*SCORES, *FIGHTS)


@dataclass(frozen=True)
class Kit:
    name: str
    affinity: str
    skills: tuple[str, ...]
    policy: Callable[[Simulation, str, str], list[Move]]  # Its moves, best first: (sim, stat, mode).
    says: str
    stat: str = "intellect"
    today: bool = False  # The affinity before its play types: the row the others are held against.
    aside: bool = False  # Shown to compare; held to nothing.


# Policies ---------------------------------------------------------------------------------------------------


def _first(sim: Simulation) -> Foe:
    assert sim.state.fight is not None
    return sim.state.fight.standing[0]


def _heavy(sim: Simulation) -> bool:
    assert sim.state.fight is not None
    return any(f.intent == "heavy" for f in sim.state.fight.standing)


def _guard(stat: str, skill: str) -> Move:
    return {"move": "guard", "stat": stat, "skill": skill}


def _hit(sim: Simulation, stat: str, skill: str) -> Move:
    return {"move": "attack", "stat": stat, "target": _first(sim).id, "skill": skill}


def _plain(attack: str, ward: str | None = None) -> Callable[[Simulation, str, str], list[Move]]:
    """One attack over and over, and the ward, if there is one, for a heavy blow."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        warding = [_guard(stat, ward)] if ward else []
        if mode == "defend":
            return warding
        ward_first = warding if mode == "fight" and _heavy(sim) else []
        return [*ward_first, _hit(sim, stat, attack)]

    return moves


def _icebreaker(sim: Simulation, stat: str, mode: str) -> list[Move]:
    foe = _first(sim)
    if mode == "defend":
        return []
    if is_held(foe):
        return [_hit(sim, stat, "hairline")]
    freeze = [_hit(sim, stat, "locked_joints")] if foe.conditions.get("chilled", 0) else []
    return [*freeze, _hit(sim, stat, "rime_dart")]


def _long_freeze(sim: Simulation, stat: str, mode: str) -> list[Move]:
    foe = _first(sim)
    if mode == "defend":
        return []
    ready = foe.conditions.get("chilled", 0) > 0 and not is_held(foe)
    return [*([_hit(sim, stat, "locked_joints")] if ready else []), _hit(sim, stat, "numbing_air")]


def _icicle_rack(sim: Simulation, stat: str, mode: str) -> list[Move]:
    assert sim.state.fight is not None
    held = sim.state.fight.counts.get("icicle", 0)
    grow = _guard(stat, "grow_a_fang")
    if mode == "defend":
        return [grow]
    enough = held >= min(3, _first(sim).hits_left - 1)
    if not enough or (mode == "fight" and _heavy(sim) and held < 3):
        return [grow]
    return [_hit(sim, stat, "all_teeth"), _hit(sim, stat, "rime_dart")]


def _drowner(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if mode == "defend":
        return []
    return [_hit(sim, stat, "water_lash" if mode == "fight" and _heavy(sim) else "lungful")]


def _millwheel(sim: Simulation, stat: str, mode: str) -> list[Move]:
    assert sim.state.fight is not None
    if mode == "defend":
        return [_guard(stat, "backwash"), _guard(stat, "round_again")]
    turning = any(e.kind == "retaliate" for e in sim.state.fight.self_effects)
    turn = [_guard(stat, "round_again")] if mode == "fight" and not turning else []
    return [*turn, _hit(sim, stat, "water_lash")]


def _ebb_and_flood(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    now, water, turn = effects.stance_of(fight), fight.counts.get("tide", 0), _guard(stat, "turn_the_tide")
    if now is None:
        return [turn]
    if mode == "defend":
        return []
    if now.name == "Low Water" and (water >= 2 or (water and mode == "fight" and _heavy(sim))):
        return [turn]
    return [_hit(sim, stat, "water_lash")]


def _floodmark(sim: Simulation, stat: str, mode: str) -> list[Move]:
    fight = sim.state.fight
    assert fight is not None
    water = fight.counts.get("tide", 0)
    if effects.stance_of(fight) is None:
        return [_guard(stat, "turn_the_tide")]
    if mode == "defend":
        return []
    if mode == "fight" and _heavy(sim) and water < 3:
        return [{"move": "guard", "stat": stat}]
    enough = water and water >= min(3, _first(sim).hits_left - 1)
    return [_hit(sim, stat, "floodmark" if enough else "water_lash")]


def _exorcist(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if mode == "defend":
        return []
    named = _first(sim).conditions.get("sundered", 0) > 0
    return [_hit(sim, stat, "y_ghost_touch" if named else "name_the_guest")]


def _stepping(attack: str, step: str, *wards: str) -> Callable[[Simulation, str, str], list[Move]]:
    """One attack over and over, and a step aside from a heavy blow, then a ward while the step cools down."""

    def moves(sim: Simulation, stat: str, mode: str) -> list[Move]:
        if mode == "defend" or (mode == "fight" and _heavy(sim)):
            aside: Move = {"move": "flee", "stat": stat, "skill": step}
            return [aside, *(_guard(stat, w) for w in wards), {"move": "guard", "stat": stat}]
        return [_hit(sim, stat, attack)]

    return moves


def _host_bear(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if effects.stance_of(sim.state.fight) is None:
        return [_guard(stat, "let_the_bear_in")]
    return [{"move": "guard", "stat": stat}] if mode == "fight" and _heavy(sim) else []


def _host_thief(sim: Simulation, stat: str, mode: str) -> list[Move]:
    if effects.stance_of(sim.state.fight) is None:
        return [_guard(stat, "let_the_thief_in")]
    return [_hit(sim, stat, "y_ghost_touch")]


KITS = (
    Kit("Frost today", "frost", ("rime_dart", "frost_shell"), _plain("rime_dart", "frost_shell"),
        "Icicle, and Frost Shell for a heavy blow", today=True),
    Kit("Icebreaker", "frost", ("rime_dart", "locked_joints", "hairline"), _icebreaker,
        "Icicle to chill, Locked Joints to freeze, Hairline while it is held; plain guards"),
    Kit("Icicle Rack", "frost", ("rime_dart", "grow_a_fang", "all_teeth"), _icicle_rack,
        "Grow a Fang until the icicles held would fell the foe, or for a heavy blow; then All Teeth"),
    Kit("Long Freeze", "frost", ("numbing_air", "locked_joints"), _long_freeze,
        "Numbing Air to chill, Locked Joints on a chilled foe; plain guards"),
    Kit("Water today", "tide", ("water_lash", "tideward"), _plain("water_lash"),
        "Water Lash over and over; Ebb is not used", today=True),
    Kit("Water today, dodging", "tide", ("water_lash", "tideward"), _stepping("water_lash", "tideward"),
        "Water Lash, and Ebb for a heavy blow; shown to compare, held to nothing", aside=True),
    Kit("Drowner", "tide", ("water_lash", "lungful"), _drowner,
        "Lungful, and Water Lash for a heavy blow; plain guards"),
    Kit("Washer", "tide", ("water_lash", "clear_spring"), _plain("water_lash", "clear_spring"),
        "Water Lash, and Clear Spring for a heavy blow"),
    Kit("Millwheel", "tide", ("water_lash", "backwash", "round_again"), _millwheel,
        "Round Again whenever it has run out, Water Lash between; Backwash first in the defense fight"),
    Kit("Ebb and Flood", "tide", ("water_lash", "turn_the_tide"), _ebb_and_flood,
        "Turn the Tide to Low Water, turn it again at 2 gathered water or for a heavy blow; Water Lash"),
    Kit("Ebb and Flood, Floodmark", "tide", ("water_lash", "turn_the_tide", "floodmark"), _floodmark,
        "Low Water throughout, a plain guard for a heavy blow, and Floodmark once the water held is enough"),
    Kit("Spirit today", "spirit", ("y_ghost_touch",), _plain("y_ghost_touch"),
        "Ghost Touch over and over", stat="resolve", today=True),
    Kit("Exorcist", "spirit", ("name_the_guest", "y_ghost_touch"), _exorcist,
        "Name the Guest, then Ghost Touch while the foe is Sundered; plain guards", stat="resolve"),
    Kit("Caller", "spirit", ("y_ghost_touch", "aunts_warning"), _plain("y_ghost_touch", "aunts_warning"),
        "Ghost Touch, and Aunt's Warning for a heavy blow", stat="resolve"),
    Kit("Ghostwalker", "spirit", ("cold_hand", "thin"), _stepping("cold_hand", "thin"),
        "Cold Hand, and Thin for a heavy blow", stat="resolve"),
    Kit("Caller and Ghostwalker", "spirit", ("cold_hand", "thin", "aunts_warning"),
        _stepping("cold_hand", "thin", "aunts_warning"),
        "Cold Hand, and Thin or else Aunt's Warning for a heavy blow", stat="resolve"),
    Kit("Host, the Bear", "spirit", ("let_the_bear_in",), _host_bear,
        "Let the Bear In once, then plain attacks, and a plain guard for a heavy blow", stat="resolve"),
    Kit("Host, the Thief", "spirit", ("y_ghost_touch", "let_the_thief_in"), _host_thief,
        "Let the Thief In once, then Ghost Touch", stat="resolve"),
)  # fmt: skip


# Playing them -----------------------------------------------------------------------------------------------


def build(rules: Rules, kit: Kit, seed: int) -> Simulation:
    """A fresh level-5 character on the affinity ruleset who holds only the kit, at rank 1."""
    data = rules.data
    order = [
        kit.stat,
        *(s for s in ("vigor", "agility", "intellect", "resolve", "presence") if s != kit.stat),
    ]
    assert set(order) == set(STATS)
    array = sorted(data.origins.stat_array, reverse=True)
    sim = Simulation(GameState(), RngStreams.from_seed(seed), rules, 1)
    create_character(
        sim,
        CharacterChoices(
            name="Sim", people=bench.SETUP["people"], origin=bench.SETUP["origin"], age=20, flaw="None",
            debt="None", stats=dict(zip(order, array, strict=True)), ruleset="affinity",
        ),
    )  # fmt: skip
    choose_profession(sim, "merchant")
    while sim.state.level < bench.LEVEL:
        level_up(sim)
    sim.state.skill_offers.clear()
    for skill_id in kit.skills:
        rarity = next(s.rarity for s in data.skills if s.id == skill_id)
        sim.emit("skill_gained", {"skill": skill_id, "rank": 1, "rarity": rarity})
    return sim


def measure(rules: Rules, kit: Kit, runs: int) -> dict[str, float]:
    """The kit's seven columns over seeds 1 to `runs`."""

    def policy(sim: Simulation, stat: str, mode: str) -> list[Move]:
        """The kit's moves, then a plain attack and a plain guard, for when the engine refuses them."""
        attack = {"move": "attack", "stat": stat, "target": _first(sim).id}
        guard = {"move": "guard", "stat": stat}
        last = [guard, attack] if mode == "defend" else [attack, guard]  # The Thief bars guarding.
        return [*kit.policy(sim, stat, mode), *last]

    fights = [s for s in bench.scenarios_for(rules.data) if s.id in FIGHTS]
    wins: dict[str, list[bool]] = {f: [] for f in FIGHTS}
    cut = exchanges = 0
    offense, survived, healed, left = [], [], [], []
    for seed in range(1, runs + 1):
        for scenario in fights:
            got = bench.fight_once(build(rules, kit, seed), scenario, kit.stat, policy)
            wins[scenario.id].append(got["win"])
            cut, exchanges = cut + got["cut"], exchanges + got["exchanges"]
        offense.append(bench.offense_fight(build(rules, kit, seed), kit.stat, policy))
        defended = bench.defense_fight(build(rules, kit, seed), kit.stat, policy)
        survived.append(defended["survived"])
        healed.append(defended["healed"])
        left.append(defended["left"])
    return {
        "offense": statistics.fmean(offense),
        "defense": statistics.fmean(survived),
        "control": cut / exchanges,
        "sustain": statistics.fmean(healed) + statistics.fmean(left) / bench.SUSTAIN_AT,
        **{f: statistics.fmean(won) for f, won in wins.items()},
    }


def _measure(args: tuple[Rules, str, int]) -> dict[str, float]:
    rules, name, runs = args
    return measure(rules, next(k for k in KITS if k.name == name), runs)


def problems(kit: Kit, row: dict[str, float], today: dict[str, float]) -> list[str]:
    """Why a kit fails; empty when it holds. A `today` row, or one set aside, is held to nothing."""
    if kit.today or kit.aside:
        return []
    found = [f"wins {row[f]:.0%} of {f}, under {bench.FLOOR:.0%}" for f in FIGHTS if row[f] < bench.FLOOR]
    if not any(row[c] > today[c] for c in COLUMNS):
        found.append("beats its affinity's today row in nothing")
    return found


def report(rules: Rules, runs: int, date: str, jobs: int = 1, note: str = "") -> str:
    work = [(rules, k.name, runs) for k in KITS]
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as pool:
            rows = list(pool.map(_measure, work))
    else:
        rows = [_measure(w) for w in work]
    today = {k.affinity: row for k, row in zip(KITS, rows, strict=True) if k.today}
    bars = bench.load_bars()
    lines = [
        f"# Affinity play types, {date}",
        "",
        f"Written by `scripts/balance_sim.py --kits` (MP, D-180), rules {bench._version()}: {runs} seeds "
        f"a row, a level-{bench.LEVEL} character on the affinity ruleset, no armour, rank 1 skills.",
        *(["", note] if note else []),
        "",
        "| Kit | Offense | Defense | Control | Sustain | 1 standard foe | 3 minions | 1 elite | Holds |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    high = []
    for kit, row in zip(KITS, rows, strict=True):
        wrong = problems(kit, row, today[kit.affinity])
        verdict = "baseline" if kit.today else "to compare" if kit.aside else "; ".join(wrong) or "yes"
        lines.append(
            f"| {kit.name} | {row['offense']:.2f} | {row['defense']:.1f} | {row['control']:.2f} "
            f"| {row['sustain']:.2f} | " + " | ".join(f"{row[f]:.0%}" for f in FIGHTS) + f" | {verdict} |"
        )
        high += [
            f"- {kit.name}: {c} {row[c]:.2f}, over twice the class bar of {bars[c]}"
            for c in SCORES
            if row[c] > 2 * bars[c]
        ]
    lines += [
        "",
        f"A kit holds if it wins at least {bench.FLOOR:.0%} of each fight and beats its affinity's today row "
        "in at least one column.",
        "",
        "**Policies.** A move the engine refuses falls to a plain attack, or a plain guard in the defense "
        "fight.",
        "",
    ]
    lines += [f"- {k.name}: {k.says}." for k in KITS]
    if high:
        lines += ["", "**Over twice a class bar** (listed, not failed):", "", *high]
    return "\n".join(lines) + "\n"
