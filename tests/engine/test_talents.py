"""Magic S2: Talents (docs/specs/magic.md J3, A3 to A5, A10, A11; D-056, D-058).

The nine canon Talents plus one fixture (a 20 % Bolt discount, J3's example) stand in for a fixture file; each
check's outcome is forced where a fight move rolls, so the rule is tested, not the dice.
"""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine import magic, talent_draw, talents
from pantheon.engine.checks import Outcome
from pantheon.engine.commands import choose_class, choose_profession, create_character
from pantheon.engine.progression import level_up
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import apply_tool, check_preview, resolve_offer
from pantheon.ui.cli.app import ledger_lines
from pantheon.world.schemas import Talent
from pantheon.world.yamlio import read_yaml
from tests.engine import one_talent
from tests.engine.test_magic import CHOICES, DATA, FIXTURES, HOUND, RULES, WOLF, fight, force, move, of

_ = force  # The fixture, re-exported for pytest.

BOLT_THRIFT = Talent.model_validate(
    {
        "id": "bolt_thrift",
        "name": "Bolt Thrift",
        "rarity": "uncommon",
        "kind": "discount",
        "params": {"target": "bolt", "percent": 20},
    }
)
DEEP_THRIFT = Talent.model_validate(
    {
        "id": "deep_thrift",
        "name": "Deep Thrift",
        "rarity": "rare",
        "kind": "discount",
        "params": {"target": "strike", "percent": 40},
    }
)
assert DATA.talents is not None
# The plain-number Talents D-197 reworked, as they were: their kinds stay, and so do the kinds' tests.
PLAIN = {
    row["id"]: Talent.model_validate(row)
    for row in read_yaml(Path(__file__).with_name("plain_talents.yaml").read_text(encoding="utf-8"))
}
CANON = tuple(PLAIN.get(t.id, t) for t in DATA.talents.talents)
TALENTS = DATA.talents.model_copy(update={"talents": (*CANON, BOLT_THRIFT, DEEP_THRIFT)})
T_RULES = replace(RULES, data=RULES.data.model_copy(update={"talents": TALENTS}))


def character(cls: str = "warden", *skills: str, seed: int = 3) -> Simulation:
    """A new character just past class and profession, holding fixture skills, with no Talent yet."""
    sim = Simulation(GameState(), RngStreams.from_seed(seed), T_RULES, 1)
    sim.emit("opening_gods_drawn", {"gods": ["drovash", "veshra"]})
    create_character(sim, CHOICES)
    resolve_offer(sim, "drovash")
    choose_class(sim, cls)
    choose_profession(sim, "merchant")
    for skill in skills:
        rarity = next(s.rarity for s in FIXTURES if s.id == skill)
        sim.emit("skill_gained", {"skill": skill, "rank": 1, "rarity": rarity})
    return sim


def given(sim: Simulation, talent_id: str, name: str = "Tally of the Storm") -> Simulation:
    """Give the character a Talent through the offer, as a player would."""
    sim.emit("talent_offered", {"options": [talent_id]})
    talents.choose_talent(sim, talent_id)
    talents.name_talent(sim, name)
    return sim


# J3 ---------------------------------------------------------------------------------------------------------


def test_d056_talent_offer_pick_name_and_facet(force: Any) -> None:
    sim = character("warden", "chain_lightning")
    talents.ensure_talent_offer(sim)
    offered = of(sim.events, "talent_offered")
    assert len(offered) == 1 and len(set(offered[0]["options"])) == 3
    talents.ensure_talent_offer(sim)  # Not again while the offer is open.
    assert len(of(sim.events, "talent_offered")) == 1

    with pytest.raises(Rejected, match="choose a Talent"):
        talents.name_talent(sim, "Too Soon")
    with pytest.raises(Rejected, match="not on offer"):
        talents.choose_talent(sim, next(t.id for t in TALENTS.talents if t.id not in offered[0]["options"]))
    sim.state.talent_offers.append("bolt_thrift")  # J3's example Talent joins the offer.
    talents.choose_talent(sim, "bolt_thrift")
    assert sim.state.talent_ids == ["bolt_thrift"] and sim.state.talent_offers == []
    with pytest.raises(Rejected, match="already has a Talent"):
        talents.choose_talent(sim, "bolt_thrift")
    for bad in ("X", "Tally 2", "A" * 41, "--"):
        with pytest.raises(Rejected, match="2 to 40"):
            talents.name_talent(sim, bad)
    talents.name_talent(sim, "Tally of the Storm")
    assert of(sim.events, "talent_named") == [{"talent": "bolt_thrift", "name": "Tally of the Storm"}]
    summary = one_talent.summary(sim.state, sim.rules.data)
    assert summary is not None
    assert (summary["name"], summary["rarity"]) == ("Tally of the Storm", "Uncommon")
    assert summary["rule"] == "Your Bolt skills cost 20 % less."

    force(Outcome.FAILURE)
    fight(sim, "strike", "strike", foes=(HOUND,))
    spent = of(move(sim, move="attack", target="f1", skill="chain_lightning")["events"], "skill_spent")
    assert spent[0]["cost"] == 7  # 8 less 20 %, rounded as traits.skill_cost rounds (8 * 20 // 100 = 1).

    sim.state.fight = None
    while sim.state.level < 11:
        level_up(sim)
    assert of(sim.events, "talent_facet_gained") == [
        {
            "tier": 2,
            "params": {"target": "bolt", "percent": 25},
            "talent": "bolt_thrift",
            "name": "Tally of the Storm",
        }
    ]
    assert one_talent.params(sim.state, sim.rules.data)["percent"] == 25


def test_d056_old_save_gets_one_talent_offer() -> None:
    """An old save (no Talent events) gets one offer at the next turn, and replay rebuilds it."""
    sim = character("warden")
    sim.emit("talent_offered", {"options": []})  # A save from before creation offered the Talent (D-080).
    old = sim.state.model_copy(deep=True)
    assert not old.talents and talents.due(old)
    start = len(sim.events)
    talents.ensure_talent_offer(sim)
    talents.ensure_talent_offer(sim)
    assert len(of(sim.events[start:], "talent_offered")) == 1
    assert replay(sim.events) == sim.state


def test_d056_a_talent_chosen_past_tier_one_gets_the_facets_already_reached() -> None:
    sim = character("warden")
    while sim.state.level < 21:
        level_up(sim)
    given(sim, "spare_motion")
    assert [p["tier"] for p in of(sim.events, "talent_facet_gained")] == [2, 3]
    assert one_talent.params(sim.state, sim.rules.data)["percent"] == 30


def test_d056_offers_leave_out_a_talent_its_class_trait_duplicates() -> None:
    for seed in range(1, 13):
        sim = character("fistsworn", seed=seed)
        sim.emit("talent_offered", {"options": []})  # An offer made once the class is known (an old save).
        talents.ensure_talent_offer(sim)
        assert "spare_motion" not in sim.state.talent_offers


def test_d056_the_unwritten_match_the_affinities_they_hold() -> None:
    sim = character("cantor")
    data = sim.rules.data
    sim.state.affinities = {"tide": 1}
    assert talent_draw.fits(sim.state, data, PLAIN["tide_thrift"])
    assert not talent_draw.fits(sim.state, data, PLAIN["ember_thrift"])
    sim.state.class_id = None
    sim.state.affinities = {}
    assert not talent_draw.fits(sim.state, data, PLAIN["tide_thrift"])
    assert talent_draw.fits(sim.state, data, PLAIN["light_feet"])


# Effects ----------------------------------------------------------------------------------------------------


def test_d056_talent_discounts_add_to_the_class_and_cap_at_half() -> None:
    """A5: Still Centre's 20 % stamina discount and a 40 % Talent add to 60 %, capped at 50 %."""
    sim = given(character("fistsworn", "iron_strike"), "deep_thrift")
    strike = next(s for s in FIXTURES if s.id == "iron_strike")
    from pantheon.engine.traits import skill_cost

    assert skill_cost(sim.state, sim.rules.data, strike.model_copy(update={"cost": 8})) == 4


def test_d056_extra_target_talent_reaches_one_more_foe_and_holds_with_bind(force: Any) -> None:
    sim = given(character("warden", "spark_bolt", "binding_thread"), "forked_path")
    force(Outcome.SUCCESS)
    fight(sim, "strike", "strike")
    events = move(sim, move="attack", target="f1", skill="spark_bolt")["events"]
    assert [p["foe"] for p in of(events, "foe_hit")] == ["f1", "f2"]
    assert of(events, "form_applied")[0]["extra"] == ["f2"]

    sim = character("warden", "binding_thread")
    sim.emit("talent_offered", {"options": ["forked_path"]})
    talents.choose_talent(sim, "forked_path")
    one_talent.held(sim.state).facets.clear()
    one_talent.hold(sim.state, "forked_path")
    extra = TALENTS.talents[3].model_copy(update={"params": {"forms": ["bind"], "count": 1}})
    sim.rules = replace(
        T_RULES,
        data=T_RULES.data.model_copy(update={"talents": TALENTS.model_copy(update={"talents": (extra,)})}),
    )
    fight(sim, "strike", "strike")
    events = move(sim, move="cast", target="f1", skill="binding_thread")["events"]
    assert [p["foe"] for p in of(events, "condition_applied")] == ["f1", "f2"]


def test_d056_lingering_talent_lengthens_every_condition(force: Any) -> None:
    sim = given(character("warden", "binding_thread"), "long_hold")
    force(Outcome.SUCCESS)
    fight(sim, "strike", "strike")
    events = move(sim, move="cast", target="f1", skill="binding_thread")["events"]
    assert of(events, "condition_applied")[0]["exchanges"] == 2  # Common Bind holds 1, Long Hold adds 1.


def test_d056_wounded_power_adds_below_half_hp_only() -> None:
    sim = given(character("warden", "spark_bolt"), "cornered_wolf", "Last Stand")
    fight(sim, "strike", "strike")
    args = {"move": "attack", "target": "f1", "skill": "spark_bolt", "stat": "intellect"}
    before = check_preview(sim.state, sim.rules.data, args).chance
    assert ("Last Stand", 10) not in magic.bonuses(sim.state, sim.rules.data, "spark_bolt", "attack", "f1")
    hurt = {"kind": "damage", "amount": sim.state.max_hp // 2 + 1, "source": "test", "reason": "x"}
    sim.emit("effect_applied", hurt)
    assert ("Last Stand", 10) in magic.bonuses(sim.state, sim.rules.data, "spark_bolt", "attack", "f1")
    assert check_preview(sim.state, sim.rules.data, args).chance > before


def test_d056_first_cast_free_pays_the_fights_first_skill_and_cannot_overspend(force: Any) -> None:
    sim = given(character("warden", "spark_bolt"), "opening_spark")
    sim.state.mana_spent = (
        sim.state.max_mana
    )  # No mana left: the free use still goes, with no overspend roll.
    force(Outcome.FAILURE)
    fight(sim, "strike", "strike")
    first = move(sim, move="attack", target="f1", skill="spark_bolt")["events"]
    assert of(first, "skill_spent")[0] | {} == {
        "skill": "spark_bolt",
        "pool": "mana",
        "cost": 0,
        "cooldown": 0,
        "free": True,
        "talent": "opening_spark",
    }
    assert not of(first, "overspend_rolled")
    sim.state.mana_spent = sim.state.max_mana  # Whatever the free turn gave back.
    second = apply_tool(
        sim, "fight_move", {"stat": "intellect", "move": "attack", "target": "f1", "skill": "spark_bolt"}
    )
    assert not second.accepted and "overspend" in (second.reason or "")


def test_d056_talent_lines_on_the_ledger() -> None:
    sim = given(character("warden"), "spare_motion", "Patient Iron")
    lines = ledger_lines(sim.events, sim.rules.data)
    assert "[bold]Talent:[/bold] Spare Motion (Common): Your Guard skills cost 20 % less" in lines
    assert "[bold]Talent named:[/bold] Patient Iron" in lines
    while sim.state.level < 11:
        level_up(sim)
    lines = ledger_lines(sim.events, sim.rules.data)
    assert "[bold]Patient Iron grows[/bold] (Tier 2): Your Guard skills cost 25 % less" in lines


def test_d056_talents_replay_to_the_same_state(force: Any) -> None:
    sim = given(character("warden", "spark_bolt"), "opening_spark")
    force(Outcome.SUCCESS)
    fight(sim, "strike", "strike", foes=(HOUND, WOLF))
    move(sim, move="attack", target="f1", skill="spark_bolt")
    assert replay(sim.events) == sim.state


def test_d056_purpose_bonus_adds_to_a_cast_of_its_purpose_outside_fights() -> None:
    sim = given(character("warden", "quiet_word"), "honest_tongue", "Plain Speech")
    meet = {"name": "Tam", "role": "ferryman", "tier": 1, "disposition": "wary"}
    assert apply_tool(sim, "introduce_npc", meet).accepted
    persuade = {
        "skill": "quiet_word",
        "purpose": "persuade",
        "target": "Tam",
        "stat": "presence",
        "challenge_tier": 1,
    }
    find = {**persuade, "purpose": "find", "target": "the hidden ledger"}
    with_talent = check_preview(sim.state, sim.rules.data, persuade).chance
    finding = check_preview(sim.state, sim.rules.data, find).chance
    one_talent.hold(sim.state)
    assert with_talent == check_preview(sim.state, sim.rules.data, persuade).chance + 10
    assert finding == check_preview(sim.state, sim.rules.data, find).chance  # Another purpose gets nothing.
