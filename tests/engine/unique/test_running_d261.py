"""The unique Talent for characters in play, the Legendary's gift, and one owner for each (MF18.S11e, D-261;
docs/specs/unique-talents.md "Characters in play" and "Fated characters and Legendary Talents")."""

import random
from typing import Any

import pytest

from pantheon.engine import talent_draw, talent_growth, talents
from pantheon.engine.progression import offer_missed_picks
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import replay
from pantheon.engine.talents_held import is_feat
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool
from pantheon.engine.unique import parts
from pantheon.engine.wasted import warning
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.talent_cards import talent_card, talent_views
from tests.engine.test_magic import DATA, HOUND, fight, of
from tests.engine.test_talent_moves_d197 import held

HAD, FEAT, LEGEND = "long_hold", "far_eye", "saved_luck"
USE = {
    **{"skill": "gift", "purpose": "other", "target": "the ferry", "stat": "presence"},
    **{"challenge_tier": 1, "stakes": "none"},
}


def running(level: int = 1, talent: str = HAD, seed: int = 3) -> Simulation:
    """Somebody whose Talent was picked before there were unique ones."""
    sim = held(talent, seed=seed)
    sim.state.level = level
    return sim


def unique(ids: list[str]) -> bool:
    return len({*ids}) == 3 and all(t.startswith("unique_") for t in ids)


def row(talent: str) -> Any:
    found = DATA.talent_of(talent)
    assert found is not None
    return found


# Characters in play -----------------------------------------------------------------------------------------


def test_d261_a_character_in_play_chooses_a_unique_talent_and_keeps_the_old_one_as_a_feat() -> None:
    sim = running()
    start = len(sim.events)
    offer_missed_picks(sim)
    three = [*sim.state.talent_offers]
    assert unique(three) and sim.state.talent_first
    assert sim.state.talent_ids == [HAD] and not is_feat(sim.state, HAD)  # Until the pick all is as it was.
    offer_missed_picks(sim)
    assert sim.state.talent_offers == three  # It waits, and is not dealt again.
    talents.choose_talent(sim, three[1])
    first, old = sim.state.talents
    assert (first.id, old.id) == (three[1], HAD) and old.name == "Mine" and first.name is None
    assert is_feat(sim.state, HAD) and not is_feat(sim.state, three[1])
    offer_missed_picks(sim)
    assert not sim.state.talent_offers  # Once.
    said = ledger_lines(sim.events[start:], DATA)
    assert any("a Talent of your own" in line and "Mine stays with you as a feat" in line for line in said)
    assert any(line.startswith("[bold]Talent:[/bold]") for line in said)


def test_eng_03_what_a_running_game_was_dealt_and_took_replays() -> None:
    sim = running()
    offer_missed_picks(sim)
    assert replay(sim.events) == sim.state
    talents.choose_talent(sim, sim.state.talent_offers[0])
    talents.name_talent(sim, "Late Bloom")
    assert replay(sim.events) == sim.state
    assert sim.state.talents[0].name == "Late Bloom"


def test_d261_both_the_new_talent_and_the_old_one_work() -> None:
    sim = running()
    offer_missed_picks(sim)
    talents.choose_talent(sim, sim.state.talent_offers[0])
    views = talent_views(sim.state, DATA)
    assert [v["feat"] for v in views] == [False, True] and all(v["about"]["lead"] for v in views)
    assert apply_tool(sim, "cast", USE).accepted  # The new one's gift.


@pytest.mark.parametrize(("level", "feats", "grows"), [(1, 0, 0), (3, 1, 0), (6, 1, 1), (9, 2, 1)])
def test_eng_07_the_old_talent_takes_no_feat_and_no_growth_from_a_level(
    level: int, feats: int, grows: int
) -> None:
    sim, seen = running(level), []
    offer_missed_picks(sim)
    while sim.state.talent_offers:
        seen.append(sim.state.talent_first)
        talents.choose_talent(sim, sim.state.talent_offers[0])
        offer_missed_picks(sim)
    assert seen == [False] * feats + [True]  # What a level owes comes first.
    assert talent_growth.growths_owed(sim.state, DATA) == grows
    ways = {g.talent.id for g in talent_growth.growths(sim.state, DATA)}
    assert (HAD in ways) == bool(grows) and not any(t.startswith("unique_") for t in ways)


def test_eng_07_levels_reached_after_the_pick_bring_their_feats() -> None:
    sim = running()
    offer_missed_picks(sim)
    talents.choose_talent(sim, sim.state.talent_offers[0])
    for level, owed in ((3, 1), (9, 1)):
        sim.state.level = level
        offer_missed_picks(sim)
        assert talent_growth.talents_owed(sim.state, DATA) == owed and not sim.state.talent_first
        talents.choose_talent(sim, sim.state.talent_offers[0])
    assert [t.start for t in sim.state.talents] == [False, True, False, False]


def test_d261_a_feats_offer_that_no_save_holds_is_dealt_the_same_again() -> None:
    """The first game's screen had shown one: with the unique Talents on, the same three come."""
    shown = []
    for on in (False, True):
        sim = running(3)
        assert DATA.unique_talents is not None
        with pytest.MonkeyPatch.context() as patch:
            patch.setitem(DATA.unique_talents.__dict__, "dealt", on)
            offer_missed_picks(sim)
        assert sim.state.talent_adds and not sim.state.talent_first
        shown.append(sim.state.talent_offers)
    assert shown[0] == shown[1]


def test_d261_nothing_is_dealt_in_a_fight_or_over_another_offer() -> None:
    sim = fight(running(), "strike", foes=(HOUND,))
    offer_missed_picks(sim)
    assert not sim.state.talent_offers
    sim = running()
    sim.emit("talent_offered", {"options": [FEAT], "adds": True, "draw": talent_draw.DRAW})
    offer_missed_picks(sim)
    assert sim.state.talent_offers == [FEAT]


def test_d261_the_choice_waits_and_play_goes_on() -> None:
    sim = running()
    offer_missed_picks(sim)
    assert apply_tool(sim, "advance_time", {"span": "day", "reason": "a day goes by"}).accepted
    assert sim.state.talent_first and unique(sim.state.talent_offers)
    with pytest.raises(Rejected, match="swap"):  # There is nothing to turn down: the old one stays anyway.
        talents.choose_talent(sim, "keep")


# The Legendary's gift ---------------------------------------------------------------------------------------


def test_d261_a_legendary_in_play_stays_the_talent_and_gets_a_gift_of_the_mix() -> None:
    sim = running(talent=LEGEND)
    sim.state.talents[0].gift = None  # Picked before there were gifts.
    sim.state.talent_offers = []
    start = len(sim.events)
    offer_missed_picks(sim)
    offer_missed_picks(sim)
    (given,) = of(sim.events[start:], "talent_gift_given")
    own = sim.state.talents[0]
    assert not sim.state.talent_offers and sim.state.talent_ids == [LEGEND]
    assert own.gift == given["gift"] and own.gift[:-1] in sim.state.affinities
    assert any("brings a gift" in line for line in ledger_lines(sim.events[start:], DATA))
    [view] = talent_views(sim.state, DATA)
    assert given["text"] in dict(view["about"]["facts"])["Outside a fight"]


def test_d261_a_legendarys_gift_works_once_a_day_and_replays() -> None:
    sim = running(talent=LEGEND)  # Picked now, so the gift came with it.
    text = of(sim.events, "talent_gift_given")[0]["text"]
    done = apply_tool(sim, "cast", USE)
    assert done.accepted and text in done.data["summary"]
    assert "used today" in str(apply_tool(sim, "cast", USE).reason)
    assert apply_tool(sim, "advance_time", {"span": "day", "reason": "a day goes by"}).accepted
    assert apply_tool(sim, "cast", USE).accepted
    assert replay(sim.events) == sim.state


def test_d261_the_card_on_offer_names_the_gift_that_the_pick_brings() -> None:
    sim = held(HAD)
    sim.state.talents = []
    sim.emit("talent_offered", {"options": [LEGEND], "draw": talent_draw.DRAW})
    says = dict(talent_card(sim.state, DATA, row(LEGEND))["facts"])["Outside a fight"]
    talents.choose_talent(sim, LEGEND)
    assert of(sim.events, "talent_gift_given")[-1]["text"] in says


# One owner for each -----------------------------------------------------------------------------------------


def test_d261_a_legendary_goes_to_one_character_until_all_have_been_held() -> None:
    state = running().state
    assert DATA.talents is not None
    every = {t.id for t in DATA.talents.talents if t.rarity == "legendary" and t.offered}
    assert len(every) == 19
    can = {t.id for t in talent_draw.legends(state, DATA)}
    assert LEGEND in can and LEGEND not in {t.id for t in talent_draw.legends(state, DATA, [LEGEND])}
    assert talent_draw.legends(state, DATA, every - {LEGEND}) == [row(LEGEND)]
    assert {t.id for t in talent_draw.legends(state, DATA, every)} == can


def test_d261_a_legendary_takes_the_last_place_of_a_new_characters_three() -> None:
    sim = held(HAD)
    sim.state.talents = []
    three = parts.offer(sim.state, DATA, RngStreams.from_seed(5), (), legend=True)
    plain = parts.offer(sim.state, DATA, RngStreams.from_seed(5), (), legend=False)
    assert three[:2] == plain[:2] and unique(plain) and row(three[2]).rarity == "legendary"


def test_d261_what_somebody_else_picks_later_changes_no_other_offer() -> None:
    """A new character's rerolls are dealt anew each time the page is drawn: they stay as they were seen."""
    dice, names = random.Random(4), [*DATA.unique_talents.affinities] if DATA.unique_talents else []
    for seed in range(60):
        mine = dice.sample(names, 3)
        three = parts.deal(mine, DATA, RngStreams.from_seed(seed))
        pool = {t for n in range(9) for t in parts.deal(mine, DATA, RngStreams.from_seed(900 + n))}
        assert parts.deal(mine, DATA, RngStreams.from_seed(seed), pool - {*three}) == three


def test_d261_a_feat_that_repeats_the_gift_is_left_out() -> None:
    assert DATA.unique_talents is not None and DATA.unique_talents.repeats
    for gift, feat in DATA.unique_talents.repeats.items():
        sim = running()
        sim.state.talents[0].id = f"unique_merciful_gust_{gift}"
        assert feat not in {t.id for t in talent_draw.eligible(sim.state, DATA)}
        sim.state.talents[0].id = "unique_merciful_gust_flame1"
        sim.state.talents[0].gift = gift  # A Legendary's works the same way.
        assert feat not in {t.id for t in talent_draw.eligible(sim.state, DATA)}


# The warning before a spell is wasted -----------------------------------------------------------------------


def test_d236_a_unique_talent_does_not_silence_the_warning_of_a_wasted_spell() -> None:
    """It notes every move and its result, which made a Success look different from a Failure."""
    for talent in (HAD, "unique_kind_thorns_life1"):
        sim = fight(held(talent, "y_douse"), "guard", foes=(HOUND,))
        shot = {"move": "attack", "stat": "intellect", "target": "f1", "skill": "y_douse"}
        assert "is blocking" in warning(sim.state, sim.rules, shot, "I throw water"), talent
