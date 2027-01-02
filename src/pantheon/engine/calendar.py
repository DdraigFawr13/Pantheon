"""In-world time (ENG-11, world/00_overview.md). Time moves only through events, never the wall clock.

The state counts minutes from the start of play, which is a dawn. A day runs from dawn to dawn (D-223). Dates,
seasons, clocks and the hour are worked out from that count.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pantheon.engine import arcs, lasting, rival, trust, weapon_magic
from pantheon.engine.oaths import lapse_offers, lapse_tests, schedule_tests
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation, change_standing
from pantheon.sealed import trace
from pantheon.world.schemas import Bounty, GameData

MONTHS = (
    "Firstthaw",
    "Mudmonth",
    "Seedtide",
    "Greenmonth",
    "Highsun",
    "Longday",
    "Haymonth",
    "Reaping",
    "Leaffall",
    "Frostcoming",
    "Deepwinter",
    "Lastdark",
)
DAYS_PER_MONTH = 30
COUNTED_DAYS_PER_YEAR = len(MONTHS) * DAYS_PER_MONTH
DAYS_PER_YEAR = COUNTED_DAYS_PER_YEAR + 5  # The Blank Days, which no Ledger records.
START_YEAR = 1140
START_DAY_OF_YEAR = MONTHS.index("Seedtide") * DAYS_PER_MONTH  # Play begins on 1 Seedtide.
SEASON_DAYS = 90
MINUTES_PER_DAY = 1440
REST_MINUTES = 6 * 60  # The least a full rest takes; it ends the next morning (world/power_tiers.md, D-223).
DAWN_HOUR = 6
SHORT_REST_MINUTES = 60


@dataclass(frozen=True)
class GameDate:
    year: int
    month: str | None  # None on a Blank Day.
    day: int

    def view(self) -> dict[str, int | str]:
        return {"day": self.day, "month": self.month or "Blank Day", "year": self.year}


def date_of(elapsed_days: int) -> GameDate:
    years, day_of_year = divmod(START_DAY_OF_YEAR + elapsed_days, DAYS_PER_YEAR)
    year = START_YEAR + years
    if day_of_year >= COUNTED_DAYS_PER_YEAR:
        return GameDate(year, None, day_of_year - COUNTED_DAYS_PER_YEAR + 1)
    month, day = divmod(day_of_year, DAYS_PER_MONTH)
    return GameDate(year, MONTHS[month], day + 1)


def format_date(date: GameDate) -> str:
    place = f"{date.day} {date.month}" if date.month else f"Blank Day {date.day},"
    return f"{place} {date.year:,} AS"


def day_and_month(day: int) -> str:
    """A day of play as the page shows it, without the year: `7 Seedtide`."""
    date = date_of(day)
    return format_date(date).removesuffix(f" {date.year:,} AS").rstrip(",")


def night_minutes(minutes: int) -> int:
    """How long a full rest begun now takes: to the next dawn, or 6 hours when dawn is nearer. Either way
    it ends on the next day (D-223 (5))."""
    return max(REST_MINUTES, MINUTES_PER_DAY - minutes % MINUTES_PER_DAY)


_HOURS = ("twelve", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven")


def hour_of(minutes: int) -> str:
    """The time of day in words, for the narrator: `about three in the afternoon`. It has no digits, because a
    digit the engine states is one the prose may use (NAR-04)."""
    hour = (DAWN_HOUR + minutes % MINUTES_PER_DAY // 60) % 24
    if hour in (0, 12):
        return "about noon" if hour else "about midnight"
    part = (
        "at night, before dawn"
        if hour < 5
        else "in the morning"
        if hour < 12
        else "in the afternoon"
        if hour < 18
        else "in the evening"
        if hour < 21
        else "at night"
    )
    return f"about {_HOURS[hour % 12]} {part}"


def counted_days(elapsed_days: int) -> int:
    """Days elapsed since the start of play, leaving out Blank Days (D-038)."""
    years, day_of_year = divmod(START_DAY_OF_YEAR + elapsed_days, DAYS_PER_YEAR)
    return years * COUNTED_DAYS_PER_YEAR + min(day_of_year, COUNTED_DAYS_PER_YEAR) - START_DAY_OF_YEAR


def clock_value(state: GameState, data: GameData, clock_id: str) -> int:
    """A clock's segments. It keeps its canon start until an event moves it, so old saves need no event."""
    if clock_id in state.clocks:
        return state.clocks[clock_id]
    return next(c.start for c in data.clocks if c.id == clock_id)


def season_step(state: GameState, clock_id: str, season_end: int) -> tuple[int, bool]:
    """How far a clock moves when a season ends, and whether its threads were neglected all season."""
    engaged = state.clocks_engaged.get(clock_id)
    neglected = engaged is None or engaged < season_end - SEASON_DAYS
    return 1 + int(neglected), neglected


def _season_turns(sim: Simulation, season_end: int) -> None:
    """One segment per clock, and one more if its threads were neglected all season (world/factions.md)."""
    state = sim.state
    for clock in sim.rules.data.clocks:
        value = clock_value(state, sim.rules.data, clock.id)
        step, neglected = season_step(state, clock.id, season_end)
        new_value = min(clock.segments, value + step)
        if new_value > value:
            sim.emit(
                "clock_advanced",
                {
                    "clock": clock.id,
                    "name": clock.name,
                    "was": value,
                    "value": new_value,
                    "segments": clock.segments,
                    "neglected": neglected,
                    "filled": new_value == clock.segments,
                },
            )


def close_bounty(sim: Simulation, bounty: Bounty, hook_id: int, outcome: str, reason: str) -> None:
    """A bounty's beat (M2d): Standing with its poster, a rumour, and its clock held back or let loose."""
    state, rewards = sim.state, sim.rules.data.rewards
    sim.emit(
        "beat_recorded",
        {"beat": bounty.id, "name": bounty.name, "outcome": outcome, "hook_id": hook_id, "reason": reason},
    )
    done = outcome == "done"
    if done:
        trace.mark_ready(sim)
    delta = rewards.standing["notable"] if done else -rewards.standing["slight"]
    change_standing(sim, bounty.poster, delta, f"{bounty.name}: {outcome}")
    if outcome != "lapsed":
        sim.standing_causes.add(bounty.poster)  # The poster's record witnessed the deed; a lapse is no deed.
    sim.emit("rumour_recorded", {"text": bounty.rumour_done if done else bounty.rumour_failed})
    if bounty.clock is None:
        return
    if not done:
        sim.beat_causes.add(bounty.clock)
        return
    clock = next(c for c in sim.rules.data.clocks if c.id == bounty.clock)
    today = counted_days(state.day)
    if (
        clock_value(state, sim.rules.data, clock.id) < clock.segments
        and state.clocks_engaged.get(clock.id) != today
    ):
        sim.emit("clock_engaged", {"clock": clock.id, "counted_day": today, "reason": bounty.name})


def _lapse_bounties(sim: Simulation) -> None:
    """A taken bounty past its deadline counts as failed; the Tallyhouse notes it."""
    for hook in sim.state.hooks:
        if hook.bounty and not hook.resolved and sim.state.day > hook.deadline_day:
            bounty = next(b for b in sim.rules.data.bounties if b.id == hook.bounty)
            close_bounty(sim, bounty, hook.id, "lapsed", "past its deadline")


def _lapse_petitions(sim: Simulation) -> None:
    """A petition past its deadline counts as ignored (world/pantheon.md, Petitions)."""
    from pantheon.engine import rare_story  # Here: it imports us, through travel and small rifts.

    state = sim.state
    for hook in state.hooks:
        if hook.petition_god and not hook.resolved and state.day > hook.deadline_day:
            payload: dict[str, Any] = {"hook_id": hook.id, "granted": False, "reason": "left too long"}
            if hook.oath_request == "trial":  # A lapsed Trial waits like a failed one (Levels (S4)).
                payload["trial_after"] = state.day + sim.rules.data.rewards.oath.trial_retry_days
                payload["god"] = hook.petition_god
            sim.emit("petition_resolved", payload)
            rare_story.price_unpaid(sim, hook)  # What a god asked back for a miracle (D-208).
            if hook.oath_hook:  # A lapsed atonement leaves the Breach and costs nothing more (D-059).
                continue
            change_standing(
                sim,
                hook.petition_god,
                -sim.rules.data.rewards.petition.ignored,
                f"ignored a petition: {hook.description}",
            )


def pass_time(sim: Simulation, minutes: int, span: str, reason: str) -> None:
    """Move the calendar, then everything time drives: seasons, deadlines, Oath offers and Burden tests."""
    from pantheon.engine import rare_story  # Here: see above.

    before, day = counted_days(sim.state.day), sim.state.day
    if span == "rest":
        weapon_magic.end(sim, "you slept")
    sim.emit("time_advanced", {"minutes": minutes, "span": span, "reason": reason})
    if sim.state.day > day and span != "rest":  # A full rest ends them itself.
        lasting.clear(sim, "day")
    after = counted_days(sim.state.day)
    for season in range(before // SEASON_DAYS + 1, after // SEASON_DAYS + 1):
        _season_turns(sim, season * SEASON_DAYS)
    _lapse_petitions(sim)
    _lapse_bounties(sim)
    trust.lapse_promises(sim)
    arcs.lapse(sim)  # M4.S2: a due beat left past its expiry is missed off-screen.
    if sim.state.profession is not None:
        rival.introduce(sim)  # A save from before D-124 meets the rival the next time time passes.
    rival.rumour(sim)
    lapse_offers(sim)
    lapse_tests(sim)
    schedule_tests(sim)
    rare_story.time_passed(sim)  # Dawns, and the shadow's return (D-208).
