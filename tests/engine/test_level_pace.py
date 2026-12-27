"""Slower levels (MF18.S4, D-256): each level up to 10 takes 250 more XP, and old games lose nothing."""

import pytest

from pantheon.engine import level_pace
from pantheon.engine.loot import tier_scale, xp_scale
from pantheon.engine.progression import gain_xp, offer_missed_picks, settle_levels
from pantheon.engine.state import GameState, apply_event, renown_cost, replay, xp_to_next
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli import tier_cards
from pantheon.ui.cli.app import ledger_lines
from tests.engine.test_magic import fight, of
from tests.engine.test_own import DATA, awake

OLD = [100, 283, 520, 800, 1118, 1470, 1852, 2263, 2700, 3162]  # Levels 1 to 10 before D-256.
FIRE = "cinder_shot"


def from_before(level: int = 1, xp: int = 0) -> Simulation:
    """A character made before levels took more XP, rebuilt from events that say nothing of it."""
    sim = awake(FIRE)
    state = GameState()
    for kind, payload in sim.events:
        apply_event(state, kind, {k: v for k, v in payload.items() if k != "bars"})
    sim.state = state
    state.level, state.xp = level, xp
    return sim


def test_eng01_each_level_of_tier_one_takes_250_more_and_no_later_one() -> None:
    assert [xp_to_next(n) for n in range(1, 11)] == [n + 250 for n in OLD]
    assert sum(xp_to_next(n) for n in range(1, 11)) == 16_768
    assert xp_to_next(0) == 0 and xp_to_next(11) == 3648 and xp_to_next(20) == 8944
    assert [renown_cost(n) for n in (0, 9, 10)] == [350, 3412, 3648]  # The Unwritten pay the same (D-119).


def test_eng09_rewards_from_tier_two_stay_as_they_were() -> None:
    state = GameState()
    state.level = 11
    assert xp_scale(state, DATA) == pytest.approx(3648 / (sum(OLD) * 1.5 / 10))
    assert tier_scale(2, DATA) == pytest.approx(
        sum(round(100 * n**1.5) for n in range(11, 21)) / sum(OLD) / 1.5
    )


def test_eng07_a_new_character_levels_at_350_and_is_told_nothing() -> None:
    sim = awake(FIRE)
    offer_missed_picks(sim)
    assert not of(sim.events, "bars_changed")
    gain_xp(sim, 349 - sim.state.xp, "minor", "setup")
    assert sim.state.level == 1
    gain_xp(sim, 1, "minor", "setup")
    assert (sim.state.level, sim.state.xp, sim.state.xp_bar) == (2, 0, 533)


def test_eng07_an_old_game_keeps_its_level_and_xp_and_is_told_once() -> None:
    sim = from_before(level=3, xp=331)
    assert sim.state.xp_bar == 520
    begun = len(sim.events)
    offer_missed_picks(sim)
    offer_missed_picks(sim)
    (said,) = [x for x in ledger_lines(sim.events[begun:], DATA) if "Slower levels" in x]
    assert "Level 10 now takes 250 more XP" in said and "770 XP in all, not 520" in said
    assert (sim.state.level, sim.state.xp, sim.state.xp_bar) == (3, 331, 770)
    assert not level_pace.due(sim.state)


def test_eng07_a_level_earned_in_a_fight_from_before_still_comes() -> None:
    sim = fight(from_before(level=3), "guard")
    sim.state.xp = 520
    offer_missed_picks(sim)
    assert not of(sim.events, "bars_changed")  # Not in the middle of a fight.
    assert "You level up after this fight" in tier_cards.after_fight(sim.state)
    sim.emit("fight_ended", {"result": "mercy"})
    assert settle_levels(sim)
    assert (sim.state.level, sim.state.xp) == (4, 0)
    offer_missed_picks(sim)
    assert sim.state.xp_bar == 1050


def test_eng07_a_trial_that_is_open_stays_open() -> None:
    sim = from_before(level=10, xp=3162)
    assert sim.state.trial_ready
    offer_missed_picks(sim)
    assert sim.state.trial_ready and not of(sim.events, "bars_changed")
    sim.state.xp -= 790  # A Setback takes a quarter of that same bar.
    offer_missed_picks(sim)
    assert tier_cards.xp_left(sim.state) == 790


def test_eng07_the_road_counts_the_bar_in_hand_and_the_longer_ones_after_it() -> None:
    sim = from_before(level=9, xp=700)
    assert tier_cards.xp_left(sim.state) == 2000 + 3412
    sim.state.old_bars = False
    assert tier_cards.xp_left(sim.state) == 2250 + 3412


def test_eng07_the_unwritten_are_told_of_renown() -> None:
    state = GameState(name="A", level=0, renown=2, old_bars=True)
    state.flags["unwritten_path"] = True
    sim = from_before()
    sim.state = state
    assert state.unwritten and state.xp_bar == 520
    level_pace.tell(sim)
    assert "up to Renown 10" in of(sim.events, "bars_changed")[0]["text"] and state.xp_bar == 770


def test_eng01_the_change_replays_to_the_same_state() -> None:
    sim = from_before()
    logged = [(k, {a: b for a, b in p.items() if a != "bars"}) for k, p in sim.events]
    begun = len(sim.events)
    level_pace.tell(sim)
    assert replay([*logged, *sim.events[begun:]]) == sim.state
