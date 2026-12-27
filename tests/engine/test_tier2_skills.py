"""D-128 to D-132: Tier 2 class skills canon, batches 1 to 5."""

from pantheon.engine.commands import choose_class, create_character
from pantheon.engine.own import NEW, adapted_s8, adapted_s9
from pantheon.engine.progression import _offer_class_skills
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.schemas import BaseClass
from tests.engine.test_combat import DATA, RULES
from tests.engine.test_magic import CHOICES

BATCH_1 = ("sellsword", "cutpurse", "elementalist", "votary", "hexer")
BATCH_2 = ("warden", "reaver", "wayfinder", "cantor", "arcanist")
BATCH_3 = ("spellblade", "wildblood", "seer", "inquisitor", "fistsworn")
BATCH_4 = ("oathknight", "marshal", "riftwalker", "gravewalker", "greenwarden")
BATCH_5 = ("wildkin", "skinchanger", "hearthwright", "runesmith", "gearwright")
COST = {"uncommon": 16, "rare": 24}


def _tier_2(class_id: str) -> list:  # type: ignore[type-arg]
    return [s for s in DATA.skills if s.tier == 2 and s.classes == (class_id,)]


def test_d128_d129_batch_classes_get_class_path_and_evolution_skills() -> None:
    for class_id in BATCH_1 + BATCH_2 + BATCH_3 + BATCH_4 + BATCH_5:
        mine = _tier_2(class_id)
        cls = DATA.class_of(class_id)
        assert isinstance(cls, BaseClass)
        for path in cls.paths:
            assert sum(1 for s in mine if s.path == path.id) == 1, (class_id, path.id)
        for evo in (e for e in DATA.evolutions if e.from_class == class_id):
            assert sum(1 for s in mine if s.evolution == evo.id) == 1, (class_id, evo.id)
        open_list = [s for s in mine if s.path is None and s.evolution is None]
        assert len(open_list) >= 6, class_id


def test_d128_tier_2_skills_cost_by_rarity_and_carry_a_blurb() -> None:
    tier_2 = [s for s in DATA.skills if s.tier == 2]
    assert tier_2
    for s in tier_2:
        assert s.cost == COST[s.rarity] and s.blurb and s.fx, s.id


def test_d128_a_tier_2_sellsword_is_offered_tier_2_sellsword_skills() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(3), RULES, 1)
    create_character(sim, CHOICES)
    choose_class(sim, "sellsword")
    sim.state.skill_offers.clear()
    sim.state.level = 11
    _offer_class_skills(sim)
    offered = sim.state.skill_offers[-1]
    assert offered and all(s in {x.id for x in _tier_2("sellsword")} for s in offered)


def test_d128_every_martial_tier_2_fight_skill_has_its_own_effect() -> None:
    """As D-112 asks of Tier 1 path skills: a Martial fight skill is more than its form."""
    for s in DATA.skills:
        if s.tier == 2 and s.affinity is None and s.form not in ("sense", "shape"):
            assert s.effects, s.id


def test_d128_d129_tier_2_own_effects_count() -> None:
    own = [e for e in DATA.effects if e.id.startswith("own_t2_")]
    assert len(own) == 80 + 70 + 68 + 71 + 72  # Batches 1 to 5 (D-128 to D-132).


RARE_KINDS = {"detonate", "execute", "steal", "trigger", "field", "summon", "overdrive"}


def test_d128_every_rare_skill_uses_a_rare_kind_and_no_uncommon_does() -> None:
    """Owner form t2s1b: a Rare skill does something new, not just bigger numbers."""
    for s in DATA.skills:
        kinds = {e.kind for e in DATA.effects if e.id in s.effects}
        if s.rarity == "rare":
            # Pathfinder's Rares (MF7.S8, S9, D-216) each have a class of their own instead: new by hand.
            # So do those of the affinities of MF15 (D-247).
            by_hand = {*adapted_s8.RULES, *adapted_s9.RULES, *(i for part in NEW for i in part.SKILLS)}
            assert kinds & RARE_KINDS or s.id in by_hand, s.id
        else:
            assert not kinds & RARE_KINDS, s.id
