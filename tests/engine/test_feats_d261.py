"""Feats: what levels bring, apart from the one Talent of the start (MF18.S11b, D-261;
docs/specs/unique-talents.md). How an offer is drawn and what a way does: test_talent_growth_d257.py and
test_talent_ways_d257.py. The page: test_talent_offers_page_d257.py."""

import pytest

from pantheon.engine import talent_growth, talents
from pantheon.engine.progression import offer_missed_picks
from pantheon.engine.state import replay
from pantheon.engine.talents_held import is_feat
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.level_page import road
from pantheon.ui.cli.talent_cards import talent_views
from tests.engine.test_magic import DATA, fight, of
from tests.engine.test_talent_growth_d257 import KEEPER, at_level

# Feats alone. A running game that is dealt a unique Talent too: unique/test_running_d261.py.
pytestmark = pytest.mark.usefixtures("before_unique")


def from_before(level: int) -> Simulation:
    """A game that reached this level when levels brought Talents, and has not been told of feats."""
    sim = at_level(level)
    sim.state.old_feats = True
    return sim


def take_all(sim: Simulation) -> tuple[int, int]:
    """Takes every feat and growth that is owed: how many of each there were."""
    had, grown = len(sim.state.talents), 0
    offer_missed_picks(sim)
    while sim.state.talent_offers:
        talents.choose_talent(sim, sim.state.talent_offers[0])
        offer_missed_picks(sim)
    while ways := talent_growth.growths(sim.state, DATA):
        talent_growth.choose(sim, ways[0].id)
        grown += 1
    return len(sim.state.talents) - had, grown


@pytest.mark.parametrize(("level", "feats", "grows"), [(2, 0, 0), (3, 1, 0), (5, 1, 0), (6, 1, 1), (9, 2, 1)])
def test_d261_by_level_9_two_feats_and_one_growth(level: int, feats: int, grows: int) -> None:
    sim = at_level(level)
    assert take_all(sim) == (feats, grows) and not of(sim.events, "feats_told")


# What the older levels had brought, and what those still to come bring: feats, growths.
OLDER = {1: (0, 0), 2: (0, 0), 3: (1, 0), 4: (1, 1), 5: (1, 1), 6: (2, 1), 7: (2, 2), 8: (2, 2), 9: (3, 2)}
BY_NINE = {1: (2, 1), 2: (2, 1), 3: (2, 1), 4: (2, 2), 5: (2, 2), 6: (3, 1), 7: (3, 2), 8: (3, 2), 9: (3, 2)}


@pytest.mark.parametrize("level", OLDER)
def test_d261_a_running_game_keeps_what_its_levels_owed_and_goes_on_by_the_new_ones(level: int) -> None:
    """ENG-07: a choice already owed is still given, and Levels reached later follow the new table."""
    sim = from_before(level)
    before = [t.model_copy(deep=True) for t in sim.state.talents]
    assert talent_growth.talents_owed(sim.state, DATA) == OLDER[level][0]  # Before it is told, too.
    now = take_all(sim)
    assert now == OLDER[level]
    assert [t.id for t in sim.state.talents][:1] == [t.id for t in before]
    sim.state.level = 9
    later = take_all(sim)
    assert (now[0] + later[0], now[1] + later[1]) == BY_NINE[level]


def test_d261_a_running_game_is_told_once_and_the_telling_replays() -> None:
    sim = from_before(4)
    was, start = sim.state.model_copy(deep=True), len(sim.events)
    offer_missed_picks(sim)
    offer_missed_picks(sim)
    (told,) = of(sim.events[start:], "feats_told")
    assert (
        told["steps"] == 4
        and "at Levels 3 and 9" in told["text"]
        and "Mine is still your Talent" in told["text"]
    )
    assert any(line.startswith("[bold]Feats:[/bold]") for line in ledger_lines(sim.events[start:], DATA))
    assert not sim.state.old_feats and sim.state.feats_from == 4
    assert replay(sim.events[start:], was) == sim.state


def test_d261_a_level_that_the_fight_on_brings_follows_the_new_table() -> None:
    sim = fight(from_before(5), "strike", "strike")
    offer_missed_picks(sim)
    assert of(sim.events, "feats_told") and not sim.state.talent_offers
    sim.state.level = 6
    assert (talent_growth.talents_owed(sim.state, DATA), talent_growth.growths_owed(sim.state, DATA)) == (
        1,
        2,
    )


def test_d261_the_unwritten_are_told_of_renown() -> None:
    sim = from_before(3)
    sim.state.level, sim.state.renown = 0, 3
    sim.state.flags["unwritten_path"] = True
    talent_growth.tell(sim)
    (told,) = of(sim.events, "feats_told")
    assert "at Renown 3 and 9" in told["text"] and told["steps"] == 3


def test_d261_only_the_first_is_the_talent_and_the_rest_are_feats() -> None:
    sim = at_level(3)
    start = len(sim.events)
    assert take_all(sim) == (1, 0)
    first, feat = sim.state.talents
    assert first.id == KEEPER and not is_feat(sim.state, first.id) and is_feat(sim.state, feat.id)
    assert [t["feat"] for t in talent_views(sim.state, DATA)] == [False, True]
    assert any(line.startswith("[bold]Feat:[/bold]") for line in ledger_lines(sim.events[start:], DATA))


def test_d261_the_road_of_a_running_game_shows_what_each_level_brought_or_will() -> None:
    sim = from_before(4)
    for _ in range(2):  # Before it is told and after.
        rows = dict(road(sim.state, DATA))
        assert "feat" in rows[3] and "feat grows" in rows[4] and "feat grows" in rows[6]
        assert "feat" not in rows[7] and "new feat" in rows[9]
        talent_growth.tell(sim)
