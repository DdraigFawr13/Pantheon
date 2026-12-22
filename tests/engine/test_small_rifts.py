"""MF.S4 (D-166, ENG-02): small rifts the engine opens, grows and closes."""

import itertools
from collections import Counter
from typing import Any

import pytest

from pantheon.engine import jobs, small_rifts
from pantheon.engine.calendar import SEASON_DAYS, clock_value
from pantheon.engine.checks import Outcome
from pantheon.engine.state import SmallRift, replay
from pantheon.narrator.assemble import due_material, state_view
from pantheon.world.schemas import FoeKind, RiftFloor
from tests.conftest import WORLD
from tests.engine.test_jobs import DATA, JOBS, Play, give

TERMS = JOBS.rifts


def opened(play: Play) -> SmallRift:
    if not play.state.small_rifts:
        play.days(TERMS.gap_days[1])
    return play.state.small_rifts[0]


def kinds(floor: RiftFloor) -> list[FoeKind]:
    found = [DATA.foe_of(f) for f in floor.foes]
    assert found and all(found)
    return [f for f in found if f is not None]


def win_floor(play: Play) -> None:
    state = play.state
    assert state.rift is not None
    small = small_rifts.find(state, state.rift.rift)
    assert small is not None
    floor = small.rift.floor(state.rift.floor)
    assert floor is not None and floor.group is not None
    kind = kinds(floor)[0]
    foe = {"name": kind.name, "tier": kind.tier, "threat": kind.threat, "kind": kind.id}
    play.do("start_fight", foes=[foe] * floor.group, reason="they come")
    play.sim.emit("fight_ended", {"result": "victory"})
    play.commit()


def go_down(play: Play, small: SmallRift) -> None:
    small = next(r for r in play.state.small_rifts if r.rift.id == small.rift.id)  # It may have grown.
    play.do("travel_to", place=small.rift.id, reason="to the rift")
    play.do("enter_rift", rift=small.rift.id, reason="down")
    play.commit()
    for floor in small.rift.floors:
        win_floor(play)
        play.do("clear_floor", reason="quiet now")
        if floor.n < len(small.rift.floors):
            play.do("descend", reason="deeper")
        play.commit()


def close(play: Play, small: SmallRift) -> dict[str, Any]:
    go_down(play, small)
    play.do("request_check", stat="vigor", difficulty="routine", challenge_tier=0)
    play.sim.checks[next(iter(play.sim.checks))] = Outcome.SUCCESS
    data = play.do("close_core", reason="broken")
    play.commit()
    return data


def test_eng02_a_small_rift_is_dealt_whole_at_the_characters_tier() -> None:
    sizes: Counter[int] = Counter()
    for seed in range(60):
        small = opened(Play(seed))
        floors = small.rift.floors
        sizes[len(floors)] += 1
        assert small.rank in ("D", "C") and [f.n for f in floors] == list(range(1, len(floors) + 1))
        assert len({f.name for f in floors}) == len(floors)
        guard = "elite" if small.rank == "C" else "standard"
        assert {k.threat for k in kinds(floors[-1])} == {guard} and floors[-1].group == 1
        for floor in floors[:-1]:  # The hardest fight is last.
            assert {k.threat for k in kinds(floor)} in ({"minion"}, {"standard"})
            assert {k.tier for k in kinds(floor)} == {1} and floor.group in (1, 2)
    assert set(sizes) == {2, 3, 4}


def test_eng02_at_most_two_are_open_and_the_next_waits_about_two_weeks() -> None:
    play = Play(3)
    first = opened(play)
    while len(play.state.small_rifts) < TERMS.max_open:
        play.days(1)
    second = play.state.small_rifts[1]
    assert TERMS.gap_days[0] <= second.opened - first.opened <= TERMS.gap_days[1]
    for _ in range(20):
        play.days(1)
        assert len(play.state.small_rifts) == TERMS.max_open
    close(play, first)
    closed_on = play.state.day
    play.do("travel_to", place="cinder_ford", reason="home")
    play.commit()
    while len(play.state.small_rifts) < TERMS.max_open:
        play.days(1)
    third = play.state.small_rifts[-1]
    assert TERMS.gap_days[0] <= third.opened - closed_on <= TERMS.gap_days[1]
    assert third.rift.id not in (first.rift.id, second.rift.id)


def test_nar05_the_narrator_and_the_map_learn_of_it_with_its_rank() -> None:
    play = Play(3)
    small = opened(play)
    place = next(p for p in play.state.locations if p.id == small.rift.id)
    assert f"rank {small.rank}" in place.description
    assert f"- {small.rift.id}: {small.rift.name}, rank {small.rank}" in due_material(play.state, WORLD)
    play.do("travel_to", place=small.rift.id, reason="there")
    play.do("enter_rift", rift=small.rift.name, reason="down")
    view = state_view(play.state, DATA)["rift"]
    assert (view["rank"], view["floors"]) == (small.rank, len(small.rift.floors))
    assert len(view["foe_kinds"]) == len(small.rift.floors[0].foes)


def test_eng02_closing_one_pays_less_than_the_stair_and_no_title() -> None:
    play = Play(3)
    small = opened(play)
    titles, day = list(play.state.titles), play.state.day
    data = close(play, small)
    assert data["closed"] and data["rank"] == small.rank and "title" not in data
    assert play.state.titles == titles and "rifts_closed" not in play.state.flags
    assert small_rifts.find(play.state, small.rift.id) is None
    assert play.state.rift is None and small.rift.id in play.state.closed_rifts
    assert play.state.clocks_engaged[TERMS.clock] == day  # It holds Rift Tide back.
    floors = [p for t, p in play.log if t == "xp_gained" and p["reason"].startswith("cleared ")]
    assert {p["amount"] for p in floors} == {DATA.rewards.xp["minor"]}
    assert replay(play.log) == play.state
    assert "there is no rift" in play.refused("enter_rift", rift=small.rift.id, reason="again")


def test_eng02_a_rift_job_is_proved_by_closing_its_rift() -> None:
    play = Play(3)
    job = give(play, "rift")
    small = small_rifts.find(play.state, job.rift)
    assert small is not None and job.rank == small.rank
    assert small.rift.name.casefold() in job.name.casefold()  # "The" is lowercase inside a sentence.
    close(play, small)
    assert play.state.jobs[-1].closed
    play.do("travel_to", place="cinder_ford", reason="home")
    assert play.do("record_beat", beat_id=job.id, outcome="done", reason="closed")["paid"]


def test_eng02_a_closed_rifts_job_leaves_the_board() -> None:
    for seed in range(30):
        play = Play(seed)
        opened(play)
        post = next((j for j in play.board() if j.kind == "rift"), None)
        if post is None:
            continue
        small = small_rifts.find(play.state, post.rift)
        assert small is not None
        close(play, small)
        play.sim.emit("arrived", {"place": "cinder_ford", "region": "ford_reaches", "name": "", "reason": ""})
        if play.state.day - play.state.boards["ford_reaches"].day < JOBS.renew_days:
            assert post.id not in {j.id for j in play.board()}
            return
    raise AssertionError("no seed posted a rift job")


def test_eng11_a_rift_left_alone_grows_then_feeds_rift_tide_once_a_season() -> None:
    play = Play(3)
    small = opened(play)
    before = len(small.rift.floors)
    play.days(TERMS.grow_days)
    grown = small_rifts.find(play.state, small.rift.id)
    assert grown is not None and len(grown.rift.floors) == before + 1
    assert [f.n for f in grown.rift.floors] == list(range(1, before + 2))
    assert grown.rift.floors[-1].foes == small.rift.floors[-1].foes  # The guardian stays last.
    fed: list[int] = []
    for _ in range(14):
        events = play.days(TERMS.grow_days)
        fed += [p["counted_day"] for t, p in events if t == "rift_stirred" and "counted_day" in p]
        assert all(len(r.rift.floors) <= TERMS.max_floors for r in play.state.small_rifts)
    assert fed and all(b - a >= SEASON_DAYS for a, b in itertools.pairwise(fed))
    assert replay(play.log) == play.state


def test_eng11_a_feeding_rift_moves_the_clock_one_segment() -> None:
    play = Play(3)
    opened(play)
    for _ in range(12):
        before = clock_value(play.state, DATA, TERMS.clock)
        events = play.days(10)
        seasons = [p for t, p in events if t == "clock_advanced" and p["clock"] == TERMS.clock]
        if any(t == "rift_stirred" and "counted_day" in p for t, p in events):
            assert clock_value(play.state, DATA, TERMS.clock) == min(
                8, before + 1 + max(0, _steps(seasons) - 1)
            )
            return
    raise AssertionError("no rift fed the clock")


def _steps(events: list[dict[str, Any]]) -> int:
    return len(events) + sum(bool(e["neglected"]) for e in events[:-1])


def test_eng02_a_rift_never_grows_around_someone_inside() -> None:
    play = Play(3)
    small = opened(play)
    play.do("travel_to", place=small.rift.id, reason="there")
    play.do("enter_rift", rift=small.rift.id, reason="down")
    play.sim.emit("time_advanced", {"minutes": 40 * 1440, "span": "days", "reason": "lost"})
    play.commit()
    same = small_rifts.find(play.state, small.rift.id)
    assert same is not None and same.rift == small.rift


def test_eng09_a_closing_roll_sometimes_turns_up_a_rare_find() -> None:
    found: Counter[str] = Counter()
    play = Play(3)
    small = opened(play)
    for rank in TERMS.finds:
        tier = JOBS.rank(rank).tier
        floors = tuple(f.model_copy(update={"tier": tier}) for f in small.rift.floors)
        rift = small.rift.model_copy(update={"floors": floors})
        one = small.model_copy(update={"rank": rank, "rift": rift})
        rolls = [small_rifts._rare_find(play.sim, JOBS, one) for _ in range(3000)]
        for data in rolls:
            if data:
                found[f"{rank}:{data['shard_rarity']}"] += 1
        odds, (rare, very_rare) = TERMS.finds[rank], TERMS.find_rarities[tier]
        assert found[f"{rank}:{rare}"] / 30 == pytest.approx(odds.rare, abs=3)
        assert found[f"{rank}:{very_rare}"] / 30 == pytest.approx(odds.very_rare, abs=2)
    assert TERMS.finds["C"].rare > TERMS.finds["D"].rare and TERMS.finds["A"].rare > TERMS.finds["B"].rare


def test_eng02_a_names_list_that_runs_out_still_names_the_next_rift() -> None:
    play = Play(3)
    theme = DATA.rift_themes[0]
    for n, name in enumerate(theme.names):
        place = {"id": f"p{n}", "name": name, "region": "ford_reaches", "region_name": "", "turn": 1}
        play.sim.emit("location_introduced", {**place, "description": ""})
    name = small_rifts._free_name(play.sim, theme)
    assert name not in theme.names and name.startswith(theme.names)


def test_eng02_no_board_no_news_of_a_rift() -> None:
    play = Play(3)
    assert not play.state.small_rifts  # None in a run's first days.
    play.do("travel_to", place="rooks_road", reason="away")
    play.commit()
    play.days(60)
    assert play.state.rifts_opened == 0 and jobs.town_of(play.state, DATA) is None
