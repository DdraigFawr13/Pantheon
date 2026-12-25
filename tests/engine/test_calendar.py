"""ENG-11: in-world time is engine state. Calendar, clocks and petitions (D-038)."""

import re
from pathlib import Path

import pytest

from pantheon.engine.calendar import (
    DAYS_PER_MONTH,
    MINUTES_PER_DAY,
    MONTHS,
    clock_value,
    counted_days,
    date_of,
    format_date,
    hour_of,
)
from pantheon.engine.commands import CharacterChoices, choose_class, choose_profession, create_character
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rules, Simulation
from pantheon.engine.tools import apply_tool, resolve_offer
from pantheon.narrator.assemble import state_view
from pantheon.world.schemas import Clock
from tests.conftest import WORLD as SHARED_WORLD

WORLD_DIR = Path(__file__).resolve().parents[2] / "world"
WORLD = SHARED_WORLD
assert WORLD.data is not None
DATA = WORLD.data
RULES = Rules(DATA, {k: f.set_by for k, f in WORLD.flags.items()})
CHOICES = CharacterChoices(
    name="Wren",
    people="saltborn",
    origin="toll_ferry_orphan",
    age=20,
    flaw="Hoards small objects",
    debt="A name owed",
    stats={"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18},
)


def sworn() -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(1), RULES, 1)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    create_character(sim, CHOICES)
    resolve_offer(sim, "drovash")
    choose_class(sim, "cutpurse")
    choose_profession(sim, "merchant")
    return sim


def next_turn(sim: Simulation) -> Simulation:
    return Simulation(sim.state, sim.rng, sim.rules, sim.turn + 1)


def advance(sim: Simulation, span: str, count: int = 1) -> dict[str, object]:
    result = apply_tool(sim, "advance_time", {"span": span, "count": count, "reason": "the road"})
    assert result.accepted, result.reason
    return result.data


def pass_days(sim: Simulation, days: int) -> Simulation:
    """Advance a long way across several turns, since one call has a limit."""
    while days > 0:
        step = min(days, 90)
        advance(sim, "days", step)
        days -= step
        sim = next_turn(sim)
    return sim


def test_eng11_play_begins_on_1_seedtide_1140() -> None:
    assert format_date(date_of(0)) == "1 Seedtide 1,140 AS"
    assert sworn().state.day == 0


@pytest.mark.parametrize(
    ("days", "expected"),
    [
        (29, "30 Seedtide 1,140 AS"),
        (30, "1 Greenmonth 1,140 AS"),
        (299, "30 Lastdark 1,140 AS"),
        (300, "Blank Day 1, 1,140 AS"),
        (304, "Blank Day 5, 1,140 AS"),
        (305, "1 Firstthaw 1,141 AS"),
        (365 + 305, "1 Firstthaw 1,142 AS"),
    ],
)
def test_eng11_dates_at_month_and_year_edges(days: int, expected: str) -> None:
    assert format_date(date_of(days)) == expected


def test_eng11_blank_days_are_not_counted() -> None:
    assert counted_days(299) == 299
    assert [counted_days(d) for d in range(300, 305)] == [300] * 5
    assert counted_days(305) == 300
    assert counted_days(306) == 301


def test_eng11_calendar_constants_agree_with_canon() -> None:
    overview = (WORLD_DIR / "00_overview.md").read_text(encoding="utf-8")
    assert all(month in overview for month in MONTHS)
    assert len(MONTHS) == 12
    assert f"twelve months of {DAYS_PER_MONTH} days" in overview
    assert "1 Seedtide 1,140 AS" in overview


def test_eng11_clock_table_agrees_with_canon() -> None:
    text = (WORLD_DIR / "factions.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| \*\*(.+?)\*\* \| (\d+) \|", text, re.M))
    assert {c.name: str(c.segments) for c in DATA.clocks} == rows
    start = re.search(r"Start state: (.+)\.", text)
    assert start is not None
    assert start.group(1) == ", ".join(f"{c.name.removeprefix('The ')} {c.start}" for c in DATA.clocks)


def test_clock_causes_are_tied_and_known() -> None:
    """J8: every clock has a cause; each is a known god or faction's Standing, or a beat of its own clock."""
    entities = {*DATA.faction_ids(), *DATA.god_ids()}
    for clock in DATA.clocks:
        assert clock.causes
        for cause in clock.causes:
            kind, _, ref = cause.partition(":")
            assert (kind == "standing" and ref in entities) or cause == f"beat:{clock.id}", cause


@pytest.mark.parametrize("cause", ["beat:rift_tide", "standing", "check:x", "standing:"])
def test_clock_cause_must_be_standing_or_its_own_beat(cause: str) -> None:
    with pytest.raises(ValueError, match="cause"):
        Clock(id="long", name="Long", segments=4, start=0, filled="x", causes=(cause,))


def test_eng11_time_moves_only_through_events() -> None:
    sim = sworn()
    data = advance(sim, "hours", 24)
    assert sim.state.day == 1
    assert data["date"] == {"day": 2, "month": "Seedtide", "year": 1140}
    assert ("time_advanced", {"minutes": 1440, "span": "hours", "reason": "the road"}) in sim.events
    assert replay(sim.events).minutes == sim.state.minutes


@pytest.mark.parametrize(
    ("span", "count"), [("days", 91), ("hours", 25), ("minutes", 241), ("days", 0), ("rest", 2), ("day", 91)]
)
def test_eng02_time_spans_have_bounds(span: str, count: int) -> None:
    sim = sworn()
    assert not apply_tool(sim, "advance_time", {"span": span, "count": count, "reason": "x"}).accepted
    assert sim.state.minutes == 0


def test_eng02_a_turn_limits_time_calls() -> None:
    sim = sworn()
    advance(sim, "hours")
    advance(sim, "hours")
    assert not apply_tool(sim, "advance_time", {"span": "hours", "reason": "again"}).accepted


def test_eng11_rest_takes_time_and_heals() -> None:
    sim = sworn()
    assert apply_tool(
        sim, "apply_effect", {"kind": "damage", "source": "hazard:fall", "reason": "x"}
    ).accepted
    assert sim.state.wounds > 0
    advance(sim, "rest")
    assert sim.state.wounds == 0
    assert sim.state.minutes == MINUTES_PER_DAY  # Begun at dawn, it ends at the next one (D-223).


def test_eng11_healing_by_rest_takes_the_same_time_and_cannot_repeat() -> None:
    sim = sworn()
    hurt = apply_tool(sim, "apply_effect", {"kind": "damage", "source": "hazard:fall", "reason": "x"})
    assert hurt.accepted
    assert apply_tool(sim, "apply_effect", {"kind": "heal", "source": "rest", "reason": "slept"}).accepted
    assert sim.state.minutes == MINUTES_PER_DAY  # Begun at dawn, it ends at the next one (D-223).
    assert not apply_tool(sim, "advance_time", {"span": "rest", "reason": "again"}).accepted
    assert sim.state.minutes == MINUTES_PER_DAY  # Begun at dawn, it ends at the next one (D-223).


@pytest.mark.parametrize(
    ("hour", "wakes"),
    [(0, 0), (2, 0), (14, 0), (17, 0), (18, 0), (19, 1), (23, 5)],  # Hours after dawn, before and after.
)
@pytest.mark.parametrize("tool", ["advance_time", "apply_effect"])
def test_eng11_a_night_ends_the_next_morning(hour: int, wakes: int, tool: str) -> None:
    """The date never stayed the same over a night's sleep, and a night ran at least 6 hours (F41, D-223)."""
    sim = sworn()
    sim.emit("effect_applied", {"kind": "damage", "amount": 9, "source": "hazard:x", "reason": "x"})
    if hour:
        advance(sim, "hours", hour)
    more = {"span": "rest"} if tool == "advance_time" else {"kind": "heal", "source": "rest"}
    assert apply_tool(sim, tool, {**more, "reason": "a bed at the inn"}).accepted
    assert (sim.state.day, sim.state.minutes % MINUTES_PER_DAY) == (1, wakes * 60)
    assert "in the morning" in hour_of(sim.state.minutes)
    assert replay(sim.events).minutes == sim.state.minutes


def test_eng11_ten_nights_move_the_date_ten_days_from_any_hour() -> None:
    sim = sworn()
    for night in range(1, 11):
        advance(sim, "hours", (night * 5) % 23 + 1)
        advance(sim, "rest")
        assert sim.state.day == night
        sim = next_turn(sim)


def test_eng11_a_night_from_an_older_save_keeps_its_six_hours() -> None:
    old = ("time_advanced", {"minutes": 360, "span": "rest", "reason": "slept"})
    assert replay([*sworn().events, old]).minutes == 360


def test_eng11_the_hour_is_told_in_words() -> None:
    said = {hour: hour_of(hour * 60 + 59) for hour in range(24)}
    assert said[0] == "about six in the morning" and said[6] == "about noon" and said[18] == "about midnight"
    assert said[9] == "about three in the afternoon" and said[12] == "about six in the evening"
    assert said[15] == "about nine at night" and said[20] == "about two at night, before dawn"
    assert len(set(said.values())) == 24
    assert not any(c.isdigit() for text in said.values() for c in text)  # NAR-04: no new number to quote.
    sim = sworn()
    assert advance(sim, "hours", 9)["hour"] == "about three in the afternoon"
    assert state_view(sim.state)["hour"] == "about three in the afternoon"


def test_eng11_rest_without_wounds_only_passes_time() -> None:
    sim = sworn()
    advance(sim, "rest")
    assert sim.state.minutes == MINUTES_PER_DAY  # Begun at dawn, it ends at the next one (D-223).
    assert not any(type_ == "effect_applied" for type_, _ in sim.events)


def test_eng11_clocks_start_from_canon_without_any_event() -> None:
    state = GameState()
    assert {c.id: clock_value(state, DATA, c.id) for c in DATA.clocks} == {
        "seat_vote": 1,
        "rift_tide": 2,
        "grain_war": 2,
        "ember_fever": 0,
        "lanterns_price": 0,
    }


def test_eng11_neglected_clock_gains_one_extra_segment_each_season() -> None:
    sim = sworn()
    pass_days(sim, 89)
    assert clock_value(sim.state, DATA, "rift_tide") == 2
    sim = next_turn(sim)
    advance(sim, "day")
    assert clock_value(sim.state, DATA, "rift_tide") == 2 + 2


def engage(sim: Simulation, clock: str = "rift_tide") -> None:
    args = {"stat": "agility", "difficulty": "routine", "challenge_tier": 1}
    assert apply_tool(sim, "request_check", args).accepted
    result = apply_tool(sim, "engage_clock", {"clock_id": clock, "reason": "closed a rift"})
    assert result.accepted, result.reason


def test_eng11_engaged_clock_gains_only_the_seasonal_segment() -> None:
    sim = sworn()
    sim = pass_days(sim, 45)
    engage(sim)
    sim = pass_days(sim, 45)
    assert clock_value(sim.state, DATA, "rift_tide") == 2 + 1
    assert clock_value(sim.state, DATA, "grain_war") == 2 + 2


def test_eng11_engaging_needs_a_tested_deed_and_counts_once_a_day() -> None:
    sim = sworn()
    assert not apply_tool(sim, "engage_clock", {"clock_id": "rift_tide", "reason": "talked"}).accepted
    engage(sim)
    assert not apply_tool(sim, "engage_clock", {"clock_id": "rift_tide", "reason": "again"}).accepted
    assert not apply_tool(sim, "engage_clock", {"clock_id": "nonsense", "reason": "x"}).accepted


def test_eng11_blank_days_do_not_bring_a_season_closer() -> None:
    """The fourth season ends after 360 counted days: day 365 of play, not day 360."""
    long_clock = Clock(id="long", name="Long", segments=99, start=0, filled="x", causes=("beat:long",))
    rules = Rules(DATA.model_copy(update={"clocks": (long_clock,)}), RULES.flag_setters)
    state = GameState()
    state.minutes = 299 * 1440
    state.clocks["long"] = 0
    state.clocks_engaged["long"] = 299
    sim = Simulation(state, RngStreams.from_seed(1), rules, 1)
    advance(sim, "days", 61)
    assert sim.state.day == 360
    assert sim.state.clocks["long"] == 0
    sim = next_turn(sim)
    advance(sim, "days", 5)
    assert sim.state.clocks["long"] == 1


def test_eng11_a_filled_clock_stops_and_says_so() -> None:
    sim = pass_days(sworn(), 90)  # Lantern's Price: 4 segments, 2 a season while neglected.
    advance(sim, "days", 90)
    assert clock_value(sim.state, DATA, "lanterns_price") == 4
    filled = [p for t, p in sim.events if t == "clock_advanced" and p["clock"] == "lanterns_price"]
    assert filled[-1]["filled"] is True
    check = {"stat": "agility", "difficulty": "routine", "challenge_tier": 1}
    assert apply_tool(sim, "request_check", check).accepted
    result = apply_tool(sim, "engage_clock", {"clock_id": "lanterns_price", "reason": "x"})
    assert not result.accepted
    assert "filled" in result.reason
    sim = next_turn(sim)
    advance(sim, "days", 90)
    assert clock_value(sim.state, DATA, "lanterns_price") == 4
    assert not [p for t, p in sim.events if t == "clock_advanced" and p["clock"] == "lanterns_price"]


def send(sim: Simulation, god: str = "drovash") -> dict[str, object]:
    args = {"god": god, "ask": "leave an offering", "due_condition": "at the next shrine"}
    result = apply_tool(sim, "send_petition", args)
    assert result.accepted, result.reason
    return result.data


def test_eng11_petition_registers_as_a_hook_for_a_sworn_god_only() -> None:
    sim = sworn()
    data = send(sim)
    hook = sim.state.hooks[-1]
    assert hook.id == data["hook_id"]
    assert hook.petition_god == "drovash"
    assert hook.deadline_day == DATA.rewards.petition.days
    args = {"god": "veshra", "ask": "x", "due_condition": "y"}
    assert not apply_tool(sim, "send_petition", args).accepted


def test_eng11_one_open_petition_per_god() -> None:
    sim = sworn()
    send(sim)
    sim = next_turn(sim)
    args = {"god": "drovash", "ask": "another", "due_condition": "y"}
    assert not apply_tool(sim, "send_petition", args).accepted


def test_eng11_granting_a_petition_raises_standing_once_and_not_in_the_turn_it_came() -> None:
    sim = sworn()
    hook_id = send(sim)["hook_id"]
    args = {"hook_id": hook_id, "granted": True, "reason": "left the offering"}
    assert not apply_tool(sim, "resolve_petition", args).accepted
    before = sim.state.standing.get("drovash", 0)
    sim = next_turn(sim)
    assert apply_tool(sim, "resolve_petition", args).accepted
    assert sim.state.standing["drovash"] == before + DATA.rewards.petition.granted
    assert sim.state.hooks[-1].resolved
    sim = next_turn(sim)
    assert not apply_tool(sim, "resolve_petition", args).accepted


def test_eng11_resolving_only_applies_to_an_open_petition() -> None:
    sim = sworn()
    plain = sim.state.hooks[0].id
    args = {"hook_id": plain, "granted": True, "reason": "x"}
    assert not apply_tool(next_turn(sim), "resolve_petition", args).accepted
    args = {"hook_id": 9999, "granted": True, "reason": "x"}
    assert not apply_tool(next_turn(sim), "resolve_petition", args).accepted


def test_eng11_an_ignored_petition_lapses_with_time_and_lowers_standing() -> None:
    sim = sworn()
    send(sim)
    before = sim.state.standing.get("drovash", 0)
    days = DATA.rewards.petition.days
    sim = next_turn(sim)
    advance(sim, "days", days)
    assert not sim.state.hooks[-1].resolved
    sim = next_turn(sim)
    advance(sim, "day")
    assert sim.state.hooks[-1].resolved
    assert sim.state.standing["drovash"] == before - DATA.rewards.petition.ignored
