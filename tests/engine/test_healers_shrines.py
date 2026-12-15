"""G-44 and G-45 (D-069): healers met in the story cure an Injury, and the engine records the last shrine.
Each test names the gap it builds."""

import re

import pytest

from pantheon.engine.calendar import MINUTES_PER_DAY
from pantheon.engine.state import START_SHRINE, GameState
from pantheon.engine.timeline import Simulation
from pantheon.engine.tools import apply_tool
from pantheon.ui.cli.app import ledger_lines
from tests.conftest import WORLD, WORLD_DIR
from tests.engine.test_combat import die, fighting
from tests.engine.test_rest_skills_regions import assert_replays, call, make, refused, turn

assert WORLD.data is not None
DATA = WORLD.data
CANON_SHRINES = {
    "cinder_ford",
    "halewick",
    "kaulgard",
    "saltmere",
    "halcyr",
    "sorrowfield",
    "greywater_shrine",
}

# G-45: the shrines are every town plus Greywater Shrine (D-069 (4)).


def test_g45_shrine_places_match_power_tiers() -> None:
    marked = {p.id for p in DATA.regions.places if p.shrine}
    assert marked == CANON_SHRINES
    text = (WORLD_DIR / "power_tiers.md").read_text(encoding="utf-8")
    line = re.search(r"The shrines are in ([^.]+)\.", text)
    assert line is not None
    names = {p.name for p in DATA.regions.places if p.shrine}
    assert all(name in line.group(1) for name in names)


def test_g45_cinder_ford_counts_from_the_start() -> None:
    assert START_SHRINE == "cinder_ford"
    assert GameState().last_shrine == "cinder_ford"


def _at(sim: Simulation, place: str) -> Simulation:
    call(sim, "travel_to", place=place, reason="the road")
    return turn(sim)


def test_g45_a_full_rest_at_a_shrine_records_it() -> None:
    sim = _at(make(), "greywater_shrine")
    call(sim, "advance_time", span="rest", reason="a night under the shrine roof")
    assert sim.state.last_shrine == "greywater_shrine"
    assert any("Greywater Shrine" in line for line in ledger_lines(sim.events))
    assert_replays(sim)


def test_g45_a_rest_away_from_a_shrine_records_nothing() -> None:
    sim = _at(make(), "sunken_stair")
    call(sim, "advance_time", span="rest", reason="a camp by the stair")
    assert sim.state.last_shrine == "cinder_ford"
    assert not any(t == "shrine_recorded" for t, _ in sim.events)


def test_g45_a_reckoning_wakes_the_character_at_the_last_shrine() -> None:
    sim = fighting()
    sim.emit(
        "arrived",
        {
            "place": "greywater_shrine",
            "name": "Greywater Shrine",
            "region": "ford_reaches",
            "region_name": "The Ford Reaches",
            "reason": "x",
        },
    )
    sim.emit("shrine_recorded", {"place": "greywater_shrine", "name": "Greywater Shrine"})
    sim.emit(
        "arrived",
        {
            "place": "sunken_stair",
            "name": "The Sunken Stair",
            "region": "ford_reaches",
            "region_name": "The Ford Reaches",
            "reason": "x",
        },
    )
    die(sim)
    assert sim.state.reckonings == 1
    assert sim.state.place == "greywater_shrine"
    reckoning = next(p for t, p in sim.events if t == "reckoning")
    assert reckoning["name"] == "Greywater Shrine"
    assert any("Greywater Shrine" in line for line in ledger_lines(sim.events))


def test_g45_an_old_reckoning_event_still_replays() -> None:
    from pantheon.engine.state import replay

    state = replay([("reckoning", {"count": 1})])
    assert state.reckonings == 1 and state.place is None


# G-44: a shrine priest or a Tallyhouse physician cures one Injury for 1 gp and 3 days' rest (D-069, D-150).


def _injured_at(place: str, coin_cp: int = 10_000) -> Simulation:
    sim = _at(make(), place)
    sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "overspent"})
    sim.emit("currency_changed", {"delta_cp": coin_cp - sim.state.purse_cp, "reason": "set the purse"})
    return sim


def test_g44_terms_come_from_data() -> None:
    assert (
        DATA.rewards.healer_cure.cost_cp == 10_000
    )  # 1 gp at 100 cp a silver, 100 sp a gold (world/economy.md, D-150).
    assert DATA.rewards.healer_cure.days == 3
    text = (WORLD_DIR / "economy.md").read_text(encoding="utf-8")
    assert "Curing one Injury" in text and "| 1 gp |" in text


@pytest.mark.parametrize(
    ("place", "healer"), [("greywater_shrine", "shrine_priest"), ("tallyhouse_of_brannock", "physician")]
)
def test_g44_a_healer_cures_for_one_gold_and_three_days(place: str, healer: str) -> None:
    sim = _injured_at(place, coin_cp=12_500)
    agility, minutes = sim.state.stats["agility"], sim.state.minutes
    call(sim, "cure_injury", healer=healer, reason="three days of poultices")
    state = sim.state
    assert state.injuries == [] and state.stats["agility"] == agility + 10
    assert state.purse_cp == 2_500
    assert state.minutes - minutes == 3 * MINUTES_PER_DAY
    cured = next(p for t, p in sim.events if t == "injury_cured")
    assert cured["healer"] == healer and cured["cost_cp"] == 10_000
    assert any("Injury cured" in line and "1 gp" in line for line in ledger_lines(sim.events))
    assert_replays(sim)


def test_g44_a_shrine_priest_rest_also_records_the_shrine() -> None:
    sim = _injured_at("greywater_shrine")
    call(sim, "cure_injury", healer="shrine_priest", reason="kept three days at the shrine")
    assert sim.state.last_shrine == "greywater_shrine"


@pytest.mark.parametrize(
    ("place", "healer", "coin", "why"),
    [
        ("sunken_stair", "shrine_priest", 10_000, "shrine"),
        ("greywater_shrine", "physician", 10_000, "Tallyhouse"),
        ("greywater_shrine", "shrine_priest", 9_999, "1 gp"),
    ],
)
def test_g44_wrong_place_or_too_little_coin_is_refused(place: str, healer: str, coin: int, why: str) -> None:
    sim = _injured_at(place, coin_cp=coin)
    assert why in refused(sim, "cure_injury", healer=healer, reason="try")


def test_g44_skill_and_healer_together_is_refused() -> None:
    sim = _injured_at("greywater_shrine")
    assert "either" in refused(sim, "cure_injury", healer="shrine_priest", skill="medicine", reason="x")
    assert "either" in refused(sim, "cure_injury", reason="x")


def test_g44_not_during_a_fight() -> None:
    sim = fighting()
    sim.emit("injury_gained", {"stat": "agility", "amount": 10, "reason": "x"})
    result = apply_tool(sim, "cure_injury", {"healer": "shrine_priest", "reason": "x"})
    assert not result.accepted and "after the fight" in result.reason
