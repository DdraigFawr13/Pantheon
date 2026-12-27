"""Professions and shards canon (owner's form prof1, 2026-12-03, D-123): recipes, perks, draughts, charms,
skill fragments, the fused-skill offer, buying shards and Uncommon shards at Tier 1."""

from typing import Any

from pantheon.engine.checks import Outcome
from pantheon.engine.loot import roll_loot, victory_loot
from pantheon.engine.professions import finish_gather
from pantheon.engine.progression import absorb_shard, fuse_fragments, pick_shard_skill, random_skill_shard
from pantheon.engine.state import replay
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.engine.tools import equip_item, use_item
from tests.engine.test_rest_skills_regions import DATA, call, make, refused, turn


def assert_replays(sim: Simulation) -> None:
    assert replay([*getattr(sim, "history", []), *sim.events]) == sim.state


def _give(sim: Simulation, item: str, n: int = 1) -> None:
    sim.emit("item_changed", {"item": item, "quantity": n, "reason": "test"})


def _check_bonuses(sim: Simulation, category: str) -> list[list[Any]]:
    call(sim, "request_check", stat="presence", difficulty="routine", challenge_tier=1, category=category)
    return [p for t, p in sim.events if t == "check_resolved"][-1].get("bonuses", [])


def test_d123_every_profession_works_and_every_crafter_has_recipes() -> None:
    crafts = DATA.crafts
    assert set(crafts.perks) == set(DATA.professions.all())
    assert set(crafts.trades) == set(DATA.professions.gathering + DATA.professions.crafting)
    assert {r.profession for r in crafts.recipes} == set(DATA.professions.crafting)
    assert {g.profession for g in crafts.gathering} == set(DATA.professions.gathering)
    assert len(crafts.recipes) == 24
    for recipe in crafts.recipes:
        out, fine = DATA.item_of(recipe.output), DATA.item_of(recipe.fine or "")
        assert out is not None
        if fine is not None:  # One rarity up.
            assert ["common", "uncommon", "rare"].index(fine.rarity) == ["common", "uncommon"].index(
                out.rarity
            ) + 1


def test_d123_a_smith_forges_a_dagger_from_ore() -> None:
    sim = turn(make(profession="smith"))
    _give(sim, "iron_ore", 2)
    result = call(sim, "craft", recipe="dagger", reason="the forge")
    assert result["outcome"] in {o.value for o in Outcome}
    assert sim.state.inventory.get("iron_ore", 0) < 2
    assert_replays(sim)


def test_d123_perks_add_to_their_check_and_the_physician_gets_ten() -> None:
    physician = turn(make(profession="physician"))
    assert ["Field surgeon", 10] in _check_bonuses(physician, "medicine")
    cook = turn(make(profession="cook"))
    assert ["Hearth-friend", 5] in _check_bonuses(cook, "persuasion")
    assert not [b for b in _check_bonuses(turn(make(profession="cook")), "lore") if b[0] == "Hearth-friend"]


def test_d123_a_gatherer_finds_one_more() -> None:
    sim = turn(make(profession="herbalist"))
    paid = finish_gather(sim, DATA.crafts.gathering_of("herbalist"), Outcome.SUCCESS, "test")  # type: ignore[arg-type]
    assert len(paid["found"]) == 3  # 2 for a success, +1 Herbwise.
    none = finish_gather(sim, DATA.crafts.gathering_of("herbalist"), Outcome.FAILURE, "test")  # type: ignore[arg-type]
    assert none["found"] == []


def test_d123_a_worn_charm_helps_its_check_and_one_is_worn_at_a_time() -> None:
    sim = turn(make(profession="smith"))
    _give(sim, "silver_ring")
    _give(sim, "rifters_cloak")
    equip_item(sim, "silver_ring")
    assert ["Your silver ring", 5] in _check_bonuses(sim, "persuasion")
    equip_item(sim, "rifters_cloak")
    assert sim.state.equipped["charm"] == "rifters_cloak"
    assert not [b for b in _check_bonuses(turn(sim), "persuasion") if b[0] == "Your silver ring"]
    assert_replays(sim)


def test_d123_draughts_restore_mana_and_refuse_when_full() -> None:
    sim = turn(make(profession="smith"))
    _give(sim, "focus_draught", 2)
    try:
        use_item(sim, "focus_draught")
        raise AssertionError("a draught with nothing to restore was used")
    except Rejected as exc:
        assert "restore nothing" in str(exc)
    sim.emit("skill_spent", {"skill": "x", "pool": "mana", "cost": 8, "cooldown": 0})
    use_item(sim, "focus_draught")
    restored = [p for t, p in sim.events if t == "pools_restored"][-1]
    assert restored["mana"] > 0 and sim.state.mana_spent == 8 - restored["mana"]
    assert_replays(sim)


def test_d123_the_merchant_sells_shards_at_sixty_percent() -> None:
    sim = turn(make(profession="merchant"))
    sim.emit("shard_gained", {"kind": "affinity", "target": "flame", "rarity": "common", "fragment": False})
    purse = sim.state.purse_cp
    call(sim, "sell_shard", index=0, reason="the Tallyhouse")
    assert sim.state.purse_cp - purse == 10_000 * 60 // 100


def test_d123_the_catalogue_has_no_path_or_retired_skill() -> None:
    taught = {
        s for a in DATA.affinities.basic for r in ("common", "uncommon") for s in DATA.shard_skills(a, r)
    }
    by_id = {s.id: s for s in DATA.skills}
    assert taught and not [s for s in taught if by_id[s].path or by_id[s].cut]
    assert all(by_id[s].affinity is not None for s in taught)


def test_d123_rift_core_loot_gives_both_kinds_of_fragment() -> None:
    kinds = {"skill": 0, "affinity": 0}
    for seed in range(1, 41):
        sim = make()
        sim.rng = type(sim.rng).from_seed(seed)
        sim.emit("shard_gained", {"kind": "affinity", "target": "x", "rarity": "common", "fragment": True})
        sim.state.rift = None
        roll_loot(sim, "rift_core", "test", "tide")
        for shard in sim.state.shards[1:]:
            kinds[shard.kind] += 1
    assert kinds["skill"] and kinds["affinity"]  # Outside a rift the core table's own 50 % applies.


def _with_skill_fragments(n: int = 3, element: str = "tide") -> Simulation:
    sim = turn(make(profession="smith"))
    for _ in range(n):
        sim.emit("shard_gained", {"kind": "skill", "target": element, "rarity": "common", "fragment": True})
    return sim


def test_d123_fused_skill_fragments_offer_three_skills_to_pick_one() -> None:
    sim = _with_skill_fragments()
    fuse_fragments(sim, "skill", "tide")
    offer = sim.state.shard_offer
    assert offer is not None and len(offer.skills) == 3 and sim.state.shards == []
    assert set(offer.skills) <= set(DATA.shard_skills("tide", "common"))
    try:
        fuse_fragments(sim, "skill", "tide")
        raise AssertionError("fused without fragments")
    except Rejected:
        pass
    pick_shard_skill(sim, offer.skills[1])
    assert sim.state.shard_offer is None
    assert sim.state.shards[-1].kind == "skill" and sim.state.shards[-1].target == offer.skills[1]
    assert_replays(sim)


def test_d123_a_shard_skill_needs_its_element() -> None:
    sim = _with_skill_fragments()
    fuse_fragments(sim, "skill", "tide")
    pick_shard_skill(sim, sim.state.shard_offer.skills[0])  # type: ignore[union-attr]
    sim.state.affinities.pop("tide", None)
    try:
        absorb_shard(sim, 0)
        raise AssertionError("absorbed without the element")
    except Rejected as exc:
        assert "rank 1 in the affinity Water" in str(exc)


def test_d123_a_pick_outside_the_offer_is_refused() -> None:
    sim = _with_skill_fragments()
    fuse_fragments(sim, "skill", "tide")
    try:
        pick_shard_skill(sim, "not_offered")
        raise AssertionError("picked outside the offer")
    except Rejected as exc:
        assert "pick one of" in str(exc)


def test_d123_the_tallyhouse_sells_common_skill_shards_only() -> None:
    sim = turn(make(profession="smith"))
    skill = DATA.shard_skills("flame", "common")[0]
    sim.emit("currency_changed", {"delta_cp": 20_000, "reason": "test"})
    purse = sim.state.purse_cp
    call(sim, "buy_shard", skill=skill, reason="the Tallyhouse")
    assert purse - sim.state.purse_cp == 10_000 and sim.state.shards[-1].target == skill
    later = turn(sim)
    uncommon = DATA.shard_skills("flame", "uncommon")[0]
    assert "sells no shard" in refused(later, "buy_shard", skill=uncommon, reason="x")
    assert "sells no shard" in refused(later, "buy_shard", skill="flame", reason="x")
    poor = turn(make(profession="smith"))
    poor.emit("currency_changed", {"delta_cp": -poor.state.purse_cp, "reason": "test"})
    assert "costs 1 gp" in refused(poor, "buy_shard", skill=skill, reason="x")


def test_d123_uncommon_skill_shards_fall_back_to_any_element() -> None:
    none = tuple(s for s in DATA.skills if (s.affinity, s.rarity) != ("space", "uncommon"))
    bare = DATA.model_copy(update={"skills": none})
    sim = make(data=bare)
    assert not bare.shard_skills("space", "uncommon")
    basic = {s for a in DATA.affinities.basic for s in DATA.shard_skills(a, "uncommon")}
    assert random_skill_shard(sim, "space", "uncommon", "test") in basic
    assert sim.state.shards[-1].rarity == "uncommon"
    # Spirit has Uncommon skills since MP.S2 (D-180), but a character without Spirit still finds none of them.
    assert DATA.shard_skills("spirit", "uncommon") and "spirit" not in sim.state.affinities
    assert {random_skill_shard(sim, "spirit", "uncommon", "test") for _ in range(30)} <= basic
    assert random_skill_shard(sim, "tide", "uncommon", "test") in DATA.shard_skills("tide", "uncommon")


def test_d123_a_fallen_elite_can_leave_an_uncommon_skill_shard() -> None:
    sure = DATA.model_copy(update={"rewards": DATA.rewards.model_copy(update={"elite_shard_percent": 100})})
    sim = turn(make(data=sure))
    call(
        sim, "start_fight", foes=[{"name": "Brute", "tier": 1, "threat": "elite", "person": True}], reason="x"
    )
    assert sim.state.fight is not None
    sim.state.fight.foes[0].hits_left = 0
    victory_loot(sim)
    assert [s for s in sim.state.shards if s.rarity == "uncommon" and s.kind == "skill" and not s.fragment]
