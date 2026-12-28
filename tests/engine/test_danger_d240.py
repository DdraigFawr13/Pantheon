"""MF13.S5 (D-240): tougher groups from Level 5, pay for a foe one Tier up, helpless foes easier to hit."""

from typing import Any

import pytest

from pantheon.engine import small_rifts
from pantheon.engine.loot import foe_xp, pay_settled, threat_xp
from pantheon.engine.magic import bonuses
from pantheon.engine.state import Fight, Foe, GameState, SmallRift
from pantheon.engine.turns_up import lines
from pantheon.narrator.assemble import due_material
from pantheon.ui.cli import glossary
from pantheon.world.schemas import JobRules, RiftFloor
from tests.conftest import WORLD
from tests.engine.test_jobs import DATA, JOBS, Play
from tests.engine.test_small_rifts import close, kinds, opened

XP = DATA.rewards.foe_xp


def at_level(level: int, seed: int = 1) -> Play:
    play = Play(seed)
    play.state.level = level
    return play


def group(floor: RiftFloor) -> tuple[int, str, int]:
    """How many foes stand on a floor, their threat and their Tier."""
    [(threat, tier)] = {(k.threat, k.tier) for k in kinds(floor)}
    assert floor.group is not None and floor.tier == tier
    return floor.group, threat, tier


# Pay.


def test_eng09_a_standard_foe_one_tier_up_pays_as_an_elite_of_the_characters_tier() -> None:
    state = GameState(level=8)
    foe = Foe(id="f1", name="Reeve", tier=2, threat="standard", hits_left=0, intent="strike")
    assert foe_xp(state, DATA, foe) == XP["elite"] == 748
    weakened = foe.model_copy(update={"threat": "minion", "was": "standard"})
    assert foe_xp(state, DATA, weakened) == XP["elite"]  # Paid as what it was (D-232).


def test_eng09_no_other_foe_pays_more_than_before() -> None:
    state = GameState(level=8)
    assert threat_xp(state, DATA, "standard", 1) == XP["standard"]
    for threat in ("minion", "elite"):
        assert threat_xp(state, DATA, threat, 2) == XP[threat] * 150 // 100
    two = GameState(level=11)  # Nothing was measured from Level 11 on.
    assert threat_xp(two, DATA, "standard", 3) < threat_xp(two, DATA, "elite", 2)


def test_eng09_talking_a_foe_one_tier_up_round_pays_half_of_the_raised_pay() -> None:
    play = at_level(8)
    pay_settled(play.sim, "the reeve", "standard", 2)
    assert [p["amount"] for t, p in play.sim.events if t == "xp_gained"] == [XP["elite"] // 2]


# Helpless foes.


@pytest.mark.parametrize("condition", ["prone", "held", "blinded"])
def test_eng05_a_helpless_foe_is_easier_to_act_against(condition: str) -> None:
    state = GameState(level=3)
    foes = [
        Foe(id=f"f{n}", name="Hound", tier=1, threat="standard", hits_left=2, intent="strike") for n in (1, 2)
    ]
    foes[0].conditions = {condition: 1}
    state.fight = Fight(foes=foes)
    for move in ("attack", "settle"):
        assert [n for _, n in bonuses(state, DATA, None, move, "f1")] == [10]
        assert not bonuses(state, DATA, None, move, "f2")
    told = "\n".join(glossary.words(DATA)[condition][1](state, DATA))
    assert told.count("Your moves against it get +2.") == 1


# Small rifts.


@pytest.mark.parametrize(
    ("level", "ordinary", "guardian", "hard"),
    [
        (4, {(2, "minion", 1), (1, "standard", 1)}, (1, "standard", 1), (1, "elite", 1)),
        (5, {(2, "standard", 1), (1, "elite", 1)}, (1, "standard", 2), (2, "minion", 2)),
        (8, {(2, "standard", 1), (1, "elite", 1)}, (1, "standard", 2), (3, "minion", 2)),
        (10, {(1, "elite", 1), (1, "standard", 2)}, (3, "minion", 2), (1, "elite", 2)),
        (11, {(2, "minion", 2), (1, "standard", 2)}, (1, "standard", 2), (1, "elite", 2)),
    ],
)
def test_eng02_a_small_rift_holds_who_the_characters_level_asks_for(
    level: int, ordinary: set[Any], guardian: Any, hard: Any
) -> None:
    seen: set[Any] = set()
    last: dict[str, Any] = {}
    for seed in range(12):
        small = opened(at_level(level, seed))
        seen |= {group(f) for f in small.rift.floors[:-1]}
        last[small.rank] = group(small.rift.floors[-1])
    assert seen == ordinary
    easy, tough = ("D", "C") if level <= 10 else ("B", "A")  # The rank goes by the character's Tier.
    assert last == {easy: guardian, tough: hard}


def grown(play: Play, small: SmallRift) -> RiftFloor:
    before = len(small.rift.floors)
    play.days(JOBS.rifts.grow_days)
    after = small_rifts.find(play.state, small.rift.id)
    assert after is not None and len(after.rift.floors) == before + 1
    return after.rift.floors[-2]


def test_eng11_a_rift_grows_by_the_level_it_opened_at() -> None:
    play = at_level(9, 3)
    small = opened(play)
    play.state.level = 11
    assert small.level == 9 and group(grown(play, small)) in {(1, "elite", 1), (1, "standard", 2)}


def test_eng10_a_rift_from_an_older_save_grows_as_it_did() -> None:
    play = at_level(4, 3)
    small = opened(play)
    old = SmallRift.model_validate({k: v for k, v in small.model_dump().items() if k != "level"})
    play.state.small_rifts[0], play.state.level = old, 9
    assert group(grown(play, old)) in {(2, "minion", 1), (1, "standard", 1)}


def test_eng02_a_rift_with_guardians_one_tier_up_is_played_and_pays_the_finds_of_its_rank() -> None:
    play = at_level(9, 3)
    small = opened(play)
    assert group(small.rift.floors[-1])[2] == 2 and JOBS.rank(small.rank).tier == 1
    found = [small_rifts._rare_find(play.sim, JOBS, small) for _ in range(300)]
    rarities = {f["shard_rarity"] for f in found if f}
    assert rarities <= set(JOBS.rifts.find_rarities[1]) and rarities
    assert close(play, small)["closed"]


def test_ops06_the_rules_refuse_a_floor_of_two_threats_and_a_missing_first_row() -> None:
    raw = JOBS.model_dump()
    raw["rifts"]["fights"][5]["guardian"] = {"standard": 1, "minion": 1}
    with pytest.raises(ValueError, match="one threat"):
        JobRules.model_validate(raw)
    raw = JOBS.model_dump()
    del raw["rifts"]["fights"][0]
    with pytest.raises(ValueError, match="start at level 0"):
        JobRules.model_validate(raw)


# What the narrator is told.


def test_nar05_the_narrator_hears_who_turns_up_from_level_four_to_ten() -> None:
    told = {level: lines(at_level(level).state, DATA) for level in range(1, 13)}
    assert [level for level, said in told.items() if said] == [4, 5, 6, 7, 8, 9, 10]
    assert "about 2 are hard (2 Tier 2 minion, or 1 Tier 2 standard with 1 Tier 1 minion)" in told[6][0]
    assert told[5][0].split("ten fights")[1] == told[6][0].split("ten fights")[1] != told[7][0]
    assert told[7][0] != told[9][0]
    assert told[9][0] in due_material(at_level(9).state, WORLD)


def test_nar05_no_foe_stands_alone_below_an_elite_a_tier_up() -> None:
    """D-266 (1): in the playtest most foes stood alone, and no blow landed after the first fight."""
    groups = [g for sizes in DATA.combat.turns_up.values() for size in sizes for g in size.groups]
    assert [g for g in groups if sum(g.values()) == 1] == [{"elite_up": 1}]
    assert "a foe that stands alone is easily kept from striking" in lines(at_level(4).state, DATA)[0]


def test_nar05_no_advice_in_a_fight_or_a_rift() -> None:
    play = at_level(9, 3)
    small = opened(play)
    play.do("travel_to", place=small.rift.id, reason="there")
    play.do("enter_rift", rift=small.rift.id, reason="down")
    assert not lines(play.state, DATA)  # A rift's floors have their own foes.
    play.do("leave_rift", reason="up")
    assert lines(play.state, DATA)
    play.do("start_fight", foes=[{"name": "Reeve", "tier": 1, "threat": "elite", "person": True}], reason="x")
    assert not lines(play.state, DATA)


def test_ops06_turns_up_covers_ten_fights_and_no_group_is_too_big() -> None:
    combat = DATA.combat
    raw = combat.model_dump()
    raw["turns_up"][5][0]["share"] = 4
    with pytest.raises(ValueError, match="of ten fights"):
        type(combat).model_validate(raw)
    raw = combat.model_dump()
    raw["turns_up"][5][0]["groups"] = [{"minion": 5}]
    with pytest.raises(ValueError, match="over max_foes"):
        type(combat).model_validate(raw)
