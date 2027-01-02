"""Ways to grow that belong to one skill alone (MF22.S9, D-317). Mana Blade's are built on what it is for:
a cut that passes through a block and siphons mana. Each outcome is forced, so the tests pin the rule."""

from typing import Any

import pytest

from pantheon.engine import skill_growth
from pantheon.engine.own import skill_ways
from pantheon.engine.state import GameState, GrownSkill, replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.ui.cli.cards import plain
from pantheon.ui.cli.growth_cards import options
from tests.engine.test_magic import force, move, of
from tests.engine.test_own import DATA, awake
from tests.engine.test_skill_growth import BEST, FIRE, HIT, MISS, TABLE, facing, grows, lost, shoot, with_ways

__all__ = ["force"]  # The fixture is imported so pytest finds it here.
BLADE = "mana_blade"
assert TABLE is not None
OWN = [w.id for w in TABLE.rows if w.skill == BLADE]


def armed(*ways: str, intents: tuple[str, ...] = ("strike", "strike"), spent: int = 40) -> Simulation:
    sim = with_ways(facing(BLADE, FIRE, foes=len(intents), intents=intents), BLADE, *ways)
    sim.state.equipped["weapon"] = "dagger"
    sim.state.mana_spent = spent
    return sim


def cut(sim: Simulation) -> dict[str, Any]:
    return shoot(sim, BLADE)


def plain_attack(sim: Simulation) -> dict[str, Any]:
    sim.state.wounds = 0  # The foes have been at it for some turns.
    return move(sim, move="attack", stat="agility", target="f1")


def mana_from(done: dict[str, Any], name: str) -> int:
    return sum(p["mana"] for p in of(done["events"], "pools_restored") if p.get("reason") == name)


def says_now(sim: Simulation, intent: str) -> None:
    assert sim.state.fight is not None
    sim.state.fight.foes[0].intent = intent


# The offer --------------------------------------------------------------------------------------------------


def test_eng07_mana_blade_is_offered_only_its_own_ways_at_every_growth() -> None:
    assert len(OWN) == 5 and {w.id for w in TABLE.rows if w.skill} == set(skill_ways.RULES)
    sim = awake(BLADE)
    sim.emit("level_up", {"level": 11, "xp_spent": 0, "gains": {}, "free_points": 0})
    for uses in TABLE.uses:
        found = grows(sim, BLADE, uses, split=9, carry=9, after_block=9)
        assert len(found) == 3 and set(found) <= set(OWN)
        assert not set(found) & set(sim.state.skill_growth.get(BLADE, GrownSkill()).ways)
        skill_growth.choose(sim, found[0])
    assert replay(sim.events, GameState()).skill_growth[BLADE].ways == sim.state.skill_growth[BLADE].ways


def test_eng07_every_way_of_its_own_names_a_skill_there_is() -> None:
    assert {w.skill for w in TABLE.rows if w.skill} <= {s.id for s in DATA.skills}


def test_eng07_no_other_skill_is_offered_them() -> None:
    sim = awake(FIRE, BLADE)
    row = next(s for s in DATA.skills if s.id == FIRE)
    assert not {w.id for w in skill_growth.fitting(sim.state, DATA, row)} & set(OWN)


def test_eng07_rewrite_it_gives_mana_blade_its_own_ways() -> None:
    """The owner took Rewrite It before Mana Blade had ways of its own, and its question stood open."""
    sim = with_ways(awake(BLADE), BLADE, "rewrite_it")
    sim.emit("way_asks", {"skill": BLADE, "ask": "rewrite"})
    old = {"skill": BLADE, "growth": 1, "options": ["split", "carry", "spare"], "ask": "rewrite"}
    sim.emit("growth_offered", old)
    skill_growth.offer(sim)
    assert sim.state.growth_offer is not None and sim.state.growth_offer.old == "rewrite_it"
    skill_growth.choose(sim, "keep")  # It may be traded first, once (D-325). Kept, it asks as before.
    assert [o["id"] for o in options(sim.state, DATA)] == [*OWN, "keep"]
    with pytest.raises(Rejected, match="choose one of"):
        skill_growth.choose(sim, "split")
    skill_growth.choose(sim, "edge_through")
    grown = sim.state.skill_growth[BLADE]
    assert (grown.ways, grown.rewritten, sim.state.growth_offer) == (["rewrite_it"], "edge_through", None)
    assert [w.id for w in skill_ways.of_skill(sim.state, DATA, BLADE)] == ["edge_through"]


def test_eng07_a_way_that_rewrite_it_gives_works_in_a_fight(force: Any) -> None:
    force(HIT)
    sim = armed("rewrite_it", intents=("guard", "strike"))
    sim.state.skill_growth[BLADE].rewritten = "drink_the_block"
    assert mana_from(cut(sim), "Drink the Block") == 8


def test_eng07_what_rewrite_it_asks_of_another_skill_stays() -> None:
    sim = with_ways(awake(FIRE), FIRE, "rewrite_it")
    sim.emit("way_asks", {"skill": FIRE, "ask": "rewrite"})
    found = skill_growth.rewrites(sim.state, DATA, FIRE)
    sim.emit("growth_offered", {"skill": FIRE, "growth": 1, "options": found, "ask": "rewrite"})
    assert found and not set(found) & set(OWN)
    assert skill_growth.standing_offer(sim.state, DATA) == sim.state.growth_offer


# What they do -----------------------------------------------------------------------------------------------


def test_eng07_drink_the_block_gives_more_mana_from_a_foe_that_blocks(force: Any) -> None:
    force(HIT)
    for intent, more in (("guard", 8), ("strike", 0)):
        done = cut(armed("drink_the_block", intents=(intent, "strike")))
        assert mana_from(done, "Mana Blade") == 8 and mana_from(done, "Drink the Block") == more
    force(MISS)
    assert mana_from(cut(armed("drink_the_block", intents=("guard", "strike"))), "Drink the Block") == 0


def test_eng07_drink_the_block_does_more_damage_to_a_foe_that_blocks(force: Any) -> None:
    force(HIT)
    for intent, more in (("guard", 1.15), ("strike", 1)):
        usual, mine = (
            lost(cut(armed(*ways, intents=(intent, "strike")))) for ways in ((), ("drink_the_block",))
        )
        assert usual and abs(mine - usual * more) < 1


def test_eng07_piercing_edge_takes_weapon_attacks_through_a_block(force: Any) -> None:
    force(HIT)
    for ways, through in ((("edge_through",), True), ((), False)):
        sim = armed(*ways)
        cut(sim)
        for _ in range(2):
            says_now(sim, "guard")
            assert (lost(plain_attack(sim)) > 0) is through
        says_now(sim, "guard")
        assert lost(plain_attack(sim)) == 0  # The edge is used up.
    sim = armed("edge_through")
    cut(sim)
    says_now(sim, "guard")
    assert lost(shoot(sim, FIRE)) == 0  # A spell doesn't use the edge.


def test_eng07_thirsty_edge_gives_mana_for_each_hit_with_the_edge(force: Any) -> None:
    force(HIT)
    sim = armed("thirsty_edge")
    assert mana_from(cut(sim), "Thirsty Edge") == 0
    assert mana_from(shoot(sim, FIRE), "Thirsty Edge") == 0
    assert [mana_from(plain_attack(sim), "Thirsty Edge") for _ in range(4)] == [4, 4, 4, 0]
    cut(sim)
    force(MISS)
    assert mana_from(plain_attack(sim), "Thirsty Edge") == 0


def test_eng07_drain_strength_weakens_the_foes_next_attack(force: Any) -> None:
    from pantheon.engine.combat import blow_percent

    force(HIT)
    found = {}
    for ways in ((), ("drain_strength",)):
        sim = armed(*ways)
        cut(sim)
        assert sim.state.fight is not None
        sizes = []
        for _ in range(2):
            says_now(sim, "strike")
            sizes.append(blow_percent(sim.state, DATA, sim.state.fight.foes[0]))
            shoot(sim, FIRE)
        found[ways] = sizes
    usual, weak = found[()], found[("drain_strength",)]
    assert weak[0] == usual[0] * 70 // 100 and weak[1] == usual[1]


@pytest.mark.parametrize(("spent", "full"), [(0, True), (8, True), (30, False)])
def test_eng07_overflow_makes_the_next_weapon_attack_bigger(force: Any, spent: int, full: bool) -> None:
    sizes = {}
    for ways in ((), ("overflow",)):
        force(HIT)
        sim = armed(*ways, spent=spent)
        cut(sim)
        sizes[ways] = [lost(plain_attack(sim)) for _ in range(2)]
    usual, mine = sizes[()], sizes[("overflow",)]
    assert abs(mine[0] - usual[0] * (1.3 if full else 1)) < 1 and mine[1] == usual[1]


def test_eng07_overflow_is_lost_on_a_miss_and_kept_through_a_spell(force: Any) -> None:
    force(HIT)
    sim = armed("overflow", spent=0)
    cut(sim)
    shoot(sim, FIRE)
    assert sim.state.fight is not None and any(k.startswith("full:") for k in sim.state.fight.own)
    force(MISS)
    plain_attack(sim)
    assert not any(k.startswith("full:") and v for k, v in sim.state.fight.own.items())


def test_eng07_overflow_filled_again_by_the_cut_that_used_it_stays(force: Any) -> None:
    force(HIT)
    sim = armed("overflow", spent=0)
    cut(sim)
    cut(sim)
    assert sim.state.fight is not None and any(
        k.startswith("full:") and v for k, v in sim.state.fight.own.items()
    )


# What is said -----------------------------------------------------------------------------------------------


def test_eng07_the_narrator_is_told_what_they_do_outside_a_fight() -> None:
    told = skill_growth.told(with_ways(awake(BLADE), BLADE, "edge_through", "overflow").state, DATA)[BLADE]
    assert "through one plain thing" in told["outside_fights"] and "torch" in told["outside_fights"]


def test_d317_rewrite_it_names_what_this_very_skill_can_choose() -> None:
    sim = awake("arcane_bolt")
    sim.emit("growth_offered", {"skill": "arcane_bolt", "growth": 1, "options": ["rewrite_it"]})
    about = options(sim.state, DATA)[0]["about"]
    said = plain(str(about))
    assert "shared" not in said and "13" not in said
    found = skill_growth.rewrites(sim.state, DATA, "arcane_bolt")
    assert found and all(skill_growth.way_name(DATA, w) in said for w in found)


def test_d317_mix_in_is_offered_only_where_it_changes_something() -> None:
    """No foe is weak to Conjuring or Binding, or resists Arcane."""
    bolt = next(s for s in DATA.skills if s.id == "arcane_bolt")
    sim = awake("arcane_bolt")
    sim.state.affinities = {"arcane": 2, "conjuring": 2, "binding": 1}
    assert skill_growth.others(sim.state, DATA, bolt) == []
    sim.state.affinities["flame"] = 1
    assert skill_growth.others(sim.state, DATA, bolt) == ["flame"]


def test_d317_carry_through_counts_only_with_another_foe_there(force: Any) -> None:
    force(BEST)
    for foes, counts in ((1, 0), (2, 1)):
        sim = facing(FIRE, foes=foes, hp=1)
        assert sim.state.fight is not None
        for foe in sim.state.fight.foes[1:]:
            foe.hp = foe.max_hp = 100_000
        shoot(sim)
        assert sim.state.skill_deeds.get(FIRE, {}).get("carry", 0) == counts
