"""Talent kinds that change how you play (docs/specs/talent-kinds.md, D-079).

Canon Talents from `world/data/talents.yaml` with the magic fixture skills; outcomes are forced where a move
rolls, so each rule is tested, not the dice.
"""

from dataclasses import replace
from typing import Any

import pytest

from pantheon.engine import talents
from pantheon.engine.checks import Outcome
from pantheon.engine.preview import chance
from pantheon.engine.progression import level_up
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected
from pantheon.engine.tools import apply_tool
from pantheon.world.schemas import OUTSIDE_KINDS, Talents
from tests.engine import one_talent
from tests.engine.test_magic import DATA, HOUND, fight, force, move, of
from tests.engine.test_talents import T_RULES, character, given

pytestmark = pytest.mark.usefixtures("even_hits")  # Its rules count in hits (MF9.S3).

_ = force  # The fixture, re-exported for pytest.

BEAR = {"name": "Cave Bear", "tier": 1, "threat": "elite", "person": True}
SALAMANDER = {"name": "Salamander", "tier": 1, "threat": "elite", "affinity": "flame", "person": True}
CROW = {"name": "Storm Crow", "tier": 1, "threat": "elite", "affinity": "storm", "person": True}
TK = ("second_element", "rider", "innate", "turncoat")
FEATURED = (*TK, "last_stand", "pool_swap")  # The Soon kinds joined the featured ones (D-084).


def _gift(sim: Any, **args: Any) -> Any:
    return apply_tool(
        sim, "cast", {"skill": "gift", "stat": "agility", "challenge_tier": 1, "target": "the wall", **args}
    )


# Two-Natured ------------------------------------------------------------------------------------------------


def test_d079_second_element_puts_on_both_elements_conditions(force: Any) -> None:
    """Cold Fire: flame also counts as frost, so a clean flame Bolt burns and holds its target."""
    sim = given(character("warden", "ember_bolt"), "cold_fire", "Cold Fire")
    force(Outcome.SUCCESS)
    fight(sim, "strike", foes=(BEAR,))
    events = move(sim, move="attack", target="f1", skill="ember_bolt")["events"]
    assert sorted(p["condition"] for p in of(events, "condition_applied")) == ["burning", "held"]
    plain = character("warden", "ember_bolt")
    fight(plain, "strike", foes=(BEAR,))
    events = move(plain, move="attack", target="f1", skill="ember_bolt")["events"]
    assert [p["condition"] for p in of(events, "condition_applied")] == ["burning"]


def test_d079_second_element_takes_the_better_weakness_and_fires_its_pairs(force: Any) -> None:
    """Against a flame foe (weak to frost, resists flame) Cold Fire's flame Bolt hits as frost: weak, +1.
    On a burning foe it fires shatter (frost on burning) by itself."""
    sim = given(character("warden", "ember_bolt"), "cold_fire", "Cold Fire")
    force(Outcome.SUCCESS)
    fight(sim, "strike", foes=(SALAMANDER,))
    hit = of(move(sim, move="attack", target="f1", skill="ember_bolt")["events"], "foe_hit")[0]
    assert (hit["hits"], hit["element"], hit["affinity"]) == (2, "weak", "frost")
    plain = character("warden", "ember_bolt")
    fight(plain, "strike", foes=(SALAMANDER,))
    hit = of(move(plain, move="attack", target="f1", skill="ember_bolt")["events"], "foe_hit")[0]
    assert (hit["hits"], hit["element"]) == (1, "resists")

    sim = given(character("warden", "ember_bolt"), "cold_fire", "Cold Fire")
    fight(sim, "strike", foes=({**BEAR, "threat": "elite"},))
    assert sim.state.fight is not None
    sim.state.fight.foes[0].conditions["burning"] = 1
    hit = of(move(sim, move="attack", target="f1", skill="ember_bolt")["events"], "foe_hit")[0]
    assert hit["pair"] == "shatter" and hit["hits"] == 2


def test_d079_second_element_works_both_ways_from_tier_four(force: Any) -> None:
    """Thunderhead Tide: tide also counts as storm; from Tier 4 storm also counts as tide (both_ways)."""
    sim = given(character("warden", "spark_bolt", "tideward"), "thunderhead_tide", "Stormwater")
    data = sim.rules.data
    from pantheon.engine.magic import skill_affinities
    from pantheon.engine.traits import skill_data

    spark, ward = skill_data(sim.state, data, "spark_bolt"), skill_data(sim.state, data, "tideward")
    assert spark is not None and ward is not None
    assert skill_affinities(sim.state, data, ward) == ["tide", "storm"]
    assert skill_affinities(sim.state, data, spark) == ["storm"]
    while sim.state.level < 31:
        level_up(sim)
    assert one_talent.params(sim.state, data)["both_ways"] == 1
    assert skill_affinities(sim.state, data, spark) == ["storm", "tide"]
    assert talents.rule("second_element", one_talent.params(sim.state, data)).startswith("Your Water")


# Stolen Weave -----------------------------------------------------------------------------------------------


def test_d079_turncoat_a_foes_blow_lends_its_element_to_the_next_skill(force: Any) -> None:
    """Thief of Weather: a storm foe's damaging blow lends storm; the next flame Bolt holds (storm) instead
    of burning (flame), and uses the lending up."""
    sim = given(character("warden", "ember_bolt"), "thief_of_weather", "Thief of Weather")
    force(Outcome.FAILURE, Outcome.SUCCESS)
    fight(sim, "strike", foes=(CROW,))
    first = move(sim, move="guard")["events"]
    assert of(first, "element_lent") == [{"element": "storm", "foe": "f1", "skills": 1}]
    assert sim.state.fight is not None and sim.state.fight.stolen_element == "storm"
    second = move(sim, move="attack", target="f1", skill="ember_bolt")["events"]
    assert [p["condition"] for p in of(second, "condition_applied")] == ["held"]
    assert of(second, "element_spent") == [{"element": "storm", "skill": "ember_bolt"}]
    assert replay(sim.events) == sim.state
    plain = character("warden", "ember_bolt")
    fight(plain, "strike", foes=(CROW,))
    assert not of(move(plain, move="guard")["events"], "element_lent")


# Second Nature ----------------------------------------------------------------------------------------------


def test_d079_rider_ward_on_every_clean_spell(force: Any) -> None:
    """Warding Hand: a clean Spark Bolt also wards this exchange, at the Common row; a miss does not."""
    sim = given(character("warden", "spark_bolt"), "warding_hand", "Open Palm")
    force(Outcome.SUCCESS, Outcome.FAILURE)
    fight(sim, "heavy", foes=(HOUND,))
    done = move(sim, move="attack", target="f1", skill="spark_bolt")
    rider = [p for p in of(done["events"], "form_applied") if p.get("rider")]
    assert rider == [{"form": "ward", "rider": True, "size": "common", "block_percent": 10}]
    assert done["result"]["block_percent"] == 10
    missed = move(sim, move="attack", target="f1", skill="spark_bolt")
    assert not [p for p in of(missed["events"], "form_applied") if p.get("rider")]
    assert missed["result"]["block_percent"] == 0


def test_d079_rider_sense_on_a_clean_strike_and_size_steps_at_tier_two(force: Any) -> None:
    """Hunter's Read: a clean Strike also senses its target (+5, Common); from Tier 2 a row larger."""
    sim = given(character("warden", "iron_strike"), "hunters_read", "Hunter's Read")
    force(Outcome.SUCCESS)
    fight(sim, "strike", foes=(BEAR,))
    move(sim, move="attack", target="f1", skill="iron_strike")
    assert sim.state.fight is not None
    assert next(f for f in sim.state.fight.foes if f.id == "f1").sense_bonus == 5
    sim.state.fight = None
    while sim.state.level < 11:
        level_up(sim)
    assert one_talent.params(sim.state, sim.rules.data)["size_step"] == 1
    fight(sim, "strike", foes=(BEAR,))
    move(sim, move="attack", target="f1", skill="iron_strike")
    assert sim.state.fight is not None
    # Uncommon row (10) plus one tier step (5): Tier 2.
    assert next(f for f in sim.state.fight.foes if f.id == "f1").sense_bonus == 15


# Odd Gift ---------------------------------------------------------------------------------------------------


def test_d079_innate_gift_works_once_a_day_with_no_roll() -> None:
    sim = given(character("warden"), "stonewalker", "Stonewalker")
    start = len(sim.events)
    result = _gift(sim, purpose="cross")
    assert result.accepted, result.reason
    events = sim.events[start:]
    assert of(events, "gift_used") == [{"purpose": "cross", "target": "the wall", "talent": "stonewalker"}]
    assert of(events, "spell_worked") == [{"purpose": "cross", "target": "the wall", "outcome": "success"}]
    assert not of(events, "check_resolved") and not of(events, "skill_spent")
    again = _gift(sim, purpose="cross")
    assert not again.accepted and "today" in again.reason
    assert not _gift(sim, purpose="open").accepted  # Not its purpose.
    assert apply_tool(sim, "advance_time", {"span": "day", "reason": "a day passes"}).accepted
    assert _gift(sim, purpose="cross").accepted
    assert replay(sim.events) == sim.state
    fight(sim, "strike", foes=(HOUND,))
    assert "fight" in _gift(sim, purpose="cross").reason


def test_d079_innate_gift_is_sure_in_the_preview_and_grows_a_use_at_tier_two() -> None:
    sim = given(character("warden"), "drowned_voices", "Drowned Voices")
    check = {
        "skill": "gift",
        "purpose": "find",
        "target": "the pool",
        "stat": "intellect",
        "challenge_tier": 2,
    }
    assert chance(sim.state, sim.rules.data, {**check, "difficulty": "hard"}) == "no roll"
    while sim.state.level < 11:
        level_up(sim)
    assert _gift(sim, purpose="find").accepted and _gift(sim, purpose="find").accepted
    assert not _gift(sim, purpose="find").accepted
    no_gift = character("warden")
    assert "no Odd Gift" in _gift(no_gift, purpose="cross").reason


# Offers and the swap ----------------------------------------------------------------------------------------


@pytest.mark.usefixtures("before_unique")
def test_d079_every_offer_holds_a_fight_talent_and_an_outside_one() -> None:
    """D-197 took the featured first pick away: one slot for fights, one for outside them, one of any sort."""
    data = T_RULES.data
    assert data.talents is not None and set(data.talents.featured_kinds) == set(FEATURED)
    for seed in range(1, 31):
        sim = character("warden", seed=seed)
        talents.ensure_talent_offer(sim)
        kinds = [t.kind for o in sim.state.talent_offers if (t := data.talent_of(o))]
        outside = {k in OUTSIDE_KINDS for k in kinds}
        assert len(kinds) == 3 and outside == {True, False}, (seed, kinds)
    one, two = character("warden", seed=5), character("warden", seed=5)
    talents.ensure_talent_offer(one)
    talents.ensure_talent_offer(two)
    assert one.state.talent_offers == two.state.talent_offers  # GAME-06: same seed, same offer.


def _old_talent(seed: int = 3) -> Any:
    """A character whose Talent was chosen before D-079: its talent_chosen event has no swap marker."""
    sim = character("warden", seed=seed)
    sim.emit("talent_offered", {"options": ["far_eye"]})
    sim.emit("talent_chosen", {"talent": "far_eye", "name": "Far Eye", "rarity": "common"})
    sim.emit("talent_named", {"name": "Long Sight"})
    return sim


def test_d079_an_old_talent_gets_one_swap_offer_and_swapping_asks_for_a_name() -> None:
    sim = _old_talent()
    assert talents.swap_due(sim.state, sim.rules.data)
    start = len(sim.events)
    talents.ensure_talent_offer(sim)
    offered = of(sim.events, "talent_offered")[-1]
    assert offered["swap"] is True and len(offered["options"]) == 3
    assert all(sim.rules.data.talent_of(o).kind in FEATURED for o in offered["options"])  # type: ignore[union-attr]
    talents.ensure_talent_offer(sim)
    assert len(of(sim.events[start:], "talent_offered")) == 1  # Not again while it is open.
    pick = offered["options"][0]
    talents.choose_talent(sim, pick)
    assert of(sim.events, "talent_swapped") == [{"from": "far_eye", "to": pick}]
    assert sim.state.talent_ids == [pick] and talents.unnamed(sim.state)
    talents.name_talent(sim, "New Weave")
    assert not talents.swap_due(sim.state, sim.rules.data)
    talents.ensure_talent_offer(sim)
    assert len(of(sim.events[start:], "talent_offered")) == 1
    assert replay(sim.events) == sim.state


def test_d079_keep_declines_the_swap_for_good() -> None:
    sim = _old_talent()
    talents.ensure_talent_offer(sim)
    with pytest.raises(Rejected, match="no swap"):
        talents.choose_talent(character("warden"), "keep")
    talents.choose_talent(sim, "keep")
    assert of(sim.events, "talent_swap_declined") == [{"talent": "far_eye"}]
    assert sim.state.talent_ids == ["far_eye"] and sim.state.talent_offers == []
    assert not talents.swap_due(sim.state, sim.rules.data)
    assert replay(sim.events) == sim.state


def test_d079_a_talent_chosen_now_never_gets_a_swap_and_old_states_fold() -> None:
    sim = given(character("warden"), "far_eye", "Far Eye")
    assert not talents.swap_due(sim.state, sim.rules.data)
    old = GameState.model_validate({"name": "Wren"})
    assert old.talent_swap_done is False and old.talents == []


def test_d079_no_featured_kinds_means_no_swap_and_a_plain_draw() -> None:
    assert T_RULES.data.talents is not None
    plain = Talents(talents=T_RULES.data.talents.talents, growth=T_RULES.data.talents.growth)
    sim = _old_talent()
    sim.rules = replace(T_RULES, data=T_RULES.data.model_copy(update={"talents": plain}))
    assert not talents.swap_due(sim.state, sim.rules.data)


def test_d079_rule_kinds_are_in_canon() -> None:
    """Two of each in D-079's batch; D-153's batch adds 3 second_element, 2 rider, 4 innate, 1 turncoat; D-197
    reworks 5 plain Talents into gifts and adds 9 more."""
    assert DATA.talents is not None
    counts = {k: sum(t.kind == k for t in DATA.talents.talents) for k in TK}
    assert counts == {"second_element": 5, "rider": 4, "innate": 20, "turncoat": 3}


def test_d079_a_persuade_gift_moves_one_person_a_step_once_a_day() -> None:
    from pantheon.world.schemas import Talent

    kind_face = Talent.model_validate(
        {
            "id": "kind_face",
            "name": "Kind Face",
            "rarity": "rare",
            "kind": "innate",
            "params": {"purpose": "persuade", "words": "a stranger warms to you", "uses": 2},
        }
    )
    assert T_RULES.data.talents is not None
    pool = T_RULES.data.talents.model_copy(update={"talents": (*T_RULES.data.talents.talents, kind_face)})
    sim = character("warden")
    sim.rules = replace(T_RULES, data=T_RULES.data.model_copy(update={"talents": pool}))
    given(sim, "kind_face", "Kind Face")
    meet = {"name": "Tam", "role": "ferryman", "tier": 1, "disposition": "wary"}
    assert apply_tool(sim, "introduce_npc", meet).accepted
    start = len(sim.events)
    assert _gift(sim, purpose="persuade", target="Tam").accepted
    assert [p["to"] for p in of(sim.events[start:], "disposition_changed")] == ["neutral"]
    again = _gift(sim, purpose="persuade", target="Tam")
    assert not again.accepted and "once today" in again.reason
    assert replay(sim.events) == sim.state
