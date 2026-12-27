"""A feat at Levels 3 and 9, and the choice of how one grows at Level 6 (MF18.S3b, D-257; the levels as in
MF18.S11b, D-261). What each way does in a fight is in test_talent_ways_d257.py."""

import pytest

from pantheon.engine import talent_growth, talents
from pantheon.engine.progression import offer_missed_picks
from pantheon.engine.state import replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli import talent_growth_cards
from pantheon.world.loader import _talent_growth_problems
from pantheon.world.schemas import OUTSIDE_KINDS, Talent
from tests.engine.test_magic import DATA, fight
from tests.engine.test_talent_moves_d197 import held

TABLE = DATA.talent_growth
assert TABLE is not None
pytestmark = pytest.mark.usefixtures("before_unique")
KEEPER = "long_hold"  # A `lingering` one: both its ways are built, and it has pairs in the table.


def at_level(level: int, talent: str = KEEPER, *skills: str, seed: int = 3) -> Simulation:
    sim = held(talent, *skills, seed=seed)
    sim.state.level = level
    return sim


def row(talent: str) -> Talent:
    found = DATA.talent_of(talent)
    assert found is not None
    return found


@pytest.mark.parametrize(("level", "owed"), [(1, 0), (2, 0), (3, 1), (6, 1), (8, 1), (9, 2), (10, 2)])
def test_d261_levels_3_and_9_bring_a_feat_each_one_offer_at_a_time(level: int, owed: int) -> None:
    sim = at_level(level)
    for left in range(owed, 0, -1):
        assert talent_growth.talents_owed(sim.state, DATA) == left
        offer_missed_picks(sim)
        assert sim.state.talent_adds and len(sim.state.talent_offers) == 3
        open_now = list(sim.state.talent_offers)
        talent_growth.offer(sim)  # A second offer waits for the first.
        assert sim.state.talent_offers == open_now
        talents.choose_talent(sim, open_now[0])
    talent_growth.offer(sim)
    assert not sim.state.talent_offers and len(sim.state.talents) == 1 + owed


def test_d257_an_offer_holds_one_for_fights_one_outside_and_one_that_works_with_a_held_one() -> None:
    for seed in range(12):
        sim = at_level(3, seed=seed)
        talent_growth.offer(sim)
        fights, outside, third = (row(t) for t in sim.state.talent_offers)
        assert fights.kind not in OUTSIDE_KINDS and outside.kind in OUTSIDE_KINDS
        found = talent_growth.partner(sim.state, DATA, third)
        assert found is not None and found[0] == "Mine" and found[1]
        assert KEEPER not in sim.state.talent_offers and len(set(sim.state.talent_offers)) == 3
        assert all(row(t).rarity != "legendary" for t in sim.state.talent_offers)


def test_d257_no_offer_comes_in_a_fight_or_before_the_first_talent() -> None:
    sim = fight(at_level(3), "strike", "strike")
    talent_growth.offer(sim)
    assert not sim.state.talent_offers
    sim = at_level(3)
    sim.state.talents = []
    assert not talent_growth.talents_owed(sim.state, DATA)


def test_d257_a_growth_shows_both_ways_and_the_same_one_may_grow_twice() -> None:
    sim = at_level(3)
    assert not talent_growth.growths(sim.state, DATA)
    with pytest.raises(Rejected, match="no feat is waiting"):
        talent_growth.choose(sim, f"{KEEPER}:1")
    sim.state.level = sim.state.feats_from = 7  # A game from the older levels: growth at 4 and at 7.
    assert [g.id for g in talent_growth.growths(sim.state, DATA)] == [f"{KEEPER}:1", f"{KEEPER}:2"]
    talent_growth.choose(sim, f"{KEEPER}:2")
    assert [g.id for g in talent_growth.growths(sim.state, DATA)] == [f"{KEEPER}:1"]
    talent_growth.choose(sim, f"{KEEPER}:1")
    assert sim.state.talents[0].ways == [2, 1] and not talent_growth.growths(sim.state, DATA)
    ways = TABLE.ways["lingering"]
    assert talent_growth.taken(sim.state, DATA, KEEPER) == [ways[1].text, ways[0].text]


def test_d257_a_feat_and_a_growth_at_once_take_both_picks_the_feat_first() -> None:
    sim = at_level(6)
    talent_growth.offer(sim)
    chosen = next(
        g.talent.id for g in talent_growth.growths(sim.state, DATA) if not g.held
    )  # Of the three on offer.
    shown = {o["id"]: o for o in talent_growth_cards.options(sim.state, DATA)}
    assert shown[f"{chosen}:1"]["needs"] == chosen and "needs" not in shown[f"{KEEPER}:1"]
    with pytest.raises(Rejected, match="first, and then it can grow"):
        talent_growth.choose(sim, f"{chosen}:1")
    talents.choose_talent(sim, chosen)
    talent_growth.choose(sim, f"{chosen}:1")
    assert [t.ways for t in sim.state.talents] == [[], [1]]


def test_d257_a_growth_waits_through_a_fight_and_a_legendary_never_grows() -> None:
    sim = fight(at_level(6), "strike", "strike")
    assert talent_growth.growths_owed(sim.state, DATA) == 1 and not talent_growth.growths(sim.state, DATA)
    with pytest.raises(Rejected, match="between fights"):
        talent_growth.choose(sim, f"{KEEPER}:1")
    legend = next(t for t in DATA.talents.talents if t.rarity == "legendary" and t.offered)
    assert talent_growth.ways_of(DATA, legend) == ()


def test_d257_a_way_that_is_not_built_is_never_offered() -> None:
    for kind, ways in TABLE.ways.items():
        for talent in (t for t in DATA.talents.talents if t.rule_key == kind and t.rarity != "legendary"):
            sim = at_level(6)
            sim.state.talents[0].id = talent.id
            offered = {g.number for g in talent_growth.growths(sim.state, DATA) if g.held}
            assert offered <= {n for n, w in enumerate(ways, 1) if w.built}, talent.id


def test_d257_a_game_from_before_it_loads_and_gets_what_its_level_is_owed() -> None:
    """ENG-07: nothing is drawn while a save loads; the offer is an event of its own."""
    sim = at_level(9)
    before = sim.state.model_copy(deep=True)
    assert not before.talent_offers and [t.id for t in before.talents] == [KEEPER]
    start = len(sim.events)
    offer_missed_picks(sim)
    again = replay(sim.events[start:], before)
    assert again.talent_offers == sim.state.talent_offers and again.talent_adds


def test_d257_the_table_names_only_kinds_there_are() -> None:
    known = {"flame", "frost"}
    assert _talent_growth_problems(DATA, known) == []
    lost = TABLE.pairs[0].model_copy(update={"of": ("no_such_kind", "jump")})
    broken = TABLE.model_copy(update={"pairs": (lost, *TABLE.pairs[1:])})
    assert _talent_growth_problems(DATA.model_copy(update={"talent_growth": broken}), known)


def test_d257_every_affinity_has_a_mark_that_stops_no_attack() -> None:
    held = TABLE.model_copy(update={"marks": {"flame": "burning", "frost": "held"}})
    (one, two) = _talent_growth_problems(DATA.model_copy(update={"talent_growth": held}), {"frost", "iron"})
    assert "no mark for iron" in one and "frost's mark held" in two
