"""MA.S5: growth by use and rift floors, and waking at a tier rise (spec affinity-magic.md J7, J8; D-136)."""

from pantheon.engine import affinity, mixes, rifts
from pantheon.engine.checks import Outcome
from pantheon.engine.magic import count_use
from pantheon.engine.progression import level_up
from pantheon.engine.state import replay, xp_to_next
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD
from tests.engine.test_affinity_learning import _set, _wake
from tests.engine.test_affinity_rite import made
from tests.engine.test_rest_skills_regions import make

assert WORLD.data is not None
DATA = WORLD.data
SKILLS = {s.id: s for s in DATA.skills}
COMMON_FLAME = "ember_brand"


def _to_level(sim: Simulation, level: int) -> None:
    while sim.state.level < level:
        sim.emit("xp_gained", {"amount": xp_to_next(sim.state.level), "kind": "milestone", "reason": "setup"})
        level_up(sim)


def _flame_from_start(value: int) -> Simulation:
    """A rite character whose third awake affinity is Flame, rolled at `value` by the rite itself."""
    sim = made()
    values = {**sim.state.affinity_values, "flame": value}
    awake = {a: values[a] for a in sim.state.affinities}
    sim.emit("affinity_values_set", {"values": values, "start": values, "people": "saltborn", "awake": awake})
    sim.emit("affinity_woke", {"affinity": "flame", "value": value, "rank": 1, "reason": "shard"})
    return sim


def _use(sim: Simulation, skill_id: str, outcome: Outcome = Outcome.SUCCESS) -> list[tuple[str, dict]]:
    before = len(sim.events)
    count_use(sim, SKILLS[skill_id], "attack", outcome)
    return [(t, p) for t, p in sim.events[before:] if t == "affinity_value_changed"]


def _replays(sim: Simulation) -> None:
    assert replay(sim.events) == sim.state


# J7: a clean use grows the skill's affinity by its aptitude, up to the day's cap.


def test_mas5_growth_by_use() -> None:
    sim = _flame_from_start(18)
    state = sim.state
    assert affinity.aptitude_tenths(state, DATA.affinity_rules, "flame") == 13  # floor(10 x 1.36).
    (changed,) = _use(sim, COMMON_FLAME)
    assert changed[1] == {
        "affinity": "flame",
        "value": 19,
        "tenths": 3,
        "rank": 1,
        "reason": "use",
        "day": 0,
        "grown": 13,
    }
    assert _use(sim, COMMON_FLAME, Outcome.FAILURE) == []  # Only a clean use grows.
    assert _use(sim, COMMON_FLAME, Outcome.SUCCESS_AT_COST) == []
    assert not any("Flame rises" in ln for ln in ledger_lines(sim.events, DATA))  # Use shows on the sheet.
    _replays(sim)


def test_mas5_daily_cap() -> None:
    sim = _flame_from_start(18)
    state = sim.state
    grown = [
        p["grown"] for _, p in (_use(sim, COMMON_FLAME) + _use(sim, COMMON_FLAME) + _use(sim, COMMON_FLAME))
    ]
    assert grown == [13, 26, 30]  # The third use gains 4 tenths.
    assert _use(sim, COMMON_FLAME) == []  # The fourth gains none.
    assert state.affinity_values["flame"] == 21 and state.affinity_tenths["flame"] == 0
    sim.emit("time_advanced", {"minutes": 1440, "reason": "a day"})  # A new day: growth starts again.
    assert [p["grown"] for _, p in _use(sim, COMMON_FLAME)] == [13]
    _replays(sim)


def test_mas5_no_affinity_passes_its_tier_cap() -> None:
    sim = _flame_from_start(18)
    _set(sim, "flame", 48)
    (changed,) = _use(sim, COMMON_FLAME)
    assert changed[1]["value"] == 49 and changed[1]["tenths"] == 0  # Tier 1's cap; the rest is lost.
    sim.emit("time_advanced", {"minutes": 1440, "reason": "a day"})
    assert _use(sim, COMMON_FLAME) == []  # At the cap nothing is emitted.
    assert sim.state.affinity_values["flame"] == 49


def test_mas5_martial_growth_goes_to_the_highest_mapped_awake() -> None:
    sim = made()
    state = sim.state
    skill_id, names = next(
        (k, v)
        for k, v in DATA.martial_affinities.items()
        if len(v) == 2
        and not set(v) & set(state.affinities)
        and SKILLS[k].pool is not None
        and SKILLS[k].form
    )
    low, high = sorted(names)
    _wake(sim, low, 20)
    assert affinity.growth_affinity(state, DATA, SKILLS[skill_id]) == low  # The only awake mapped one.
    (changed,) = _use(sim, skill_id)
    assert changed[1]["affinity"] == low
    _set(sim, high, 30)  # Higher, but hidden (three awake fill Tier 1): it never takes the growth.
    assert high not in state.affinities
    assert affinity.growth_affinity(state, DATA, SKILLS[skill_id]) == low
    # Hidden mapped affinities never grow from a martial skill; with none awake, nothing grows.
    other = next(
        k
        for k, v in DATA.martial_affinities.items()
        if not set(v) & set(state.affinities) and SKILLS[k].pool is not None and SKILLS[k].form
    )
    assert _use(sim, other) == []


def test_mas5_class_ruleset_never_grows() -> None:
    sim = make()
    before = dict(sim.state.affinities)
    assert _use(sim, COMMON_FLAME) == []
    assert sim.state.affinities == before and sim.state.affinity_values == {}


# Rift floors: a cleared floor raises the rift's affinity, counted toward the same daily cap.


def _clear(sim: Simulation, floor: int = 1) -> None:
    rift = DATA.rift_of("sunken_stair")
    assert rift is not None and rift.affinity == "tide"
    sim.emit("rift_entered", {"rift": rift.id, "floor": floor, "name": "x", "tier": 1, "reason": "x"})
    sim.emit("fight_ended", {"result": "victory"})
    rifts.clear_floor(sim, "search")
    sim.emit("rift_left", {"rift": rift.id, "from_floor": floor, "reason": "x"})


def test_mas5_rift_floor_points() -> None:
    sim = made()
    state = sim.state
    start = state.affinity_values["tide"]  # Saltborn: Water is innate and awake.
    before = len(sim.events)
    _clear(sim)
    changed = [p for t, p in sim.events[before:] if t == "affinity_value_changed"]
    assert changed == [
        {
            "affinity": "tide",
            "value": start + 2,
            "tenths": 0,
            "rank": affinity.band(DATA.affinity_rules, start + 2),
            "reason": "rift",
            "day": 0,
            "grown": 20,
        }
    ]
    assert f"Water rises to {start + 2}." in ledger_lines(sim.events[before:], DATA)
    state.rift_cleared.clear()
    _clear(sim)  # The same day: only 10 tenths are left under the cap.
    assert state.affinity_values["tide"] == start + 3 and state.affinity_grown["tide"] == 30
    state.rift_cleared.clear()
    before = len(sim.events)
    _clear(sim)
    assert not [t for t, _ in sim.events[before:] if t == "affinity_value_changed"]


def test_mas5_rift_floor_class_ruleset_unchanged() -> None:
    sim = make()
    before = dict(sim.state.affinities)
    _clear(sim)
    assert sim.state.affinities == before and sim.state.affinity_values == {}


# J8, the waiting half: with three awake, a fourth at 10 or more wakes only once the tier rises.


def test_mas5_wake_waits_for_room() -> None:
    sim = made()
    state = sim.state
    third = next(a for a in DATA.affinities.basic if a not in state.affinities)
    _wake(sim, third, 12)
    fourth = next(a for a in DATA.affinities.basic if a not in state.affinities)
    affinity.raise_value(sim, fourth, 150 - 10 * state.affinity_values[fourth], "shard")
    assert state.affinity_values[fourth] == 15 and fourth not in state.affinities
    _to_level(sim, 10)
    assert fourth not in state.affinities  # Still Tier 1.
    before = len(sim.events)
    _to_level(sim, 11)
    assert state.tier == 2 and state.affinities[fourth] == 1
    woke = [p for t, p in sim.events[before:] if t == "affinity_woke"]
    assert woke == [
        {"affinity": fourth, "value": 15, "rank": 1, "reason": "tier", "mix": mixes.of(state, DATA)}
    ]
    label = DATA.affinities.label(fourth)
    assert f"[bold]{label}[/bold] wakes in you: 15." in ledger_lines(sim.events[before:], DATA)
    _replays(sim)
