"""D-128: Tier 2 class skill offers (tier lists, evolution-only skills, Tier 1 fallback)."""

import dataclasses
from pathlib import Path

import pytest

from pantheon.engine.commands import choose_class, create_character
from pantheon.engine.progression import _offer_class_skills
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.world.loader import CanonError, load_data
from pantheon.world.schemas import Skill
from tests.engine.test_combat import DATA, RULES
from tests.engine.test_magic import CHOICES
from tests.world.test_data import WORLD


def _skill(skill_id: str, **extra: object) -> Skill:
    row: dict[str, object] = {"id": skill_id, "name": skill_id, "form": "strike", "rarity": "rare"}
    row.update({"classes": ("sellsword",), "pool": "stamina", "cost": 12, "tier": 2, **extra})
    return Skill(**row)  # type: ignore[arg-type]


TIER_2 = (
    _skill("t2_a"),
    _skill("t2_b"),
    _skill("t2_c"),
    _skill("t2_evo", evolution="swordmaster"),
    _skill("t2_other_evo", evolution="emberblade"),
)


def _sim(skills: tuple[Skill, ...], level: int, class_id: str = "sellsword") -> Simulation:
    tier_1 = tuple(s for s in DATA.skills if s.tier == 1)  # Canon Tier 2 lists aside: only the fixture's.
    rules = dataclasses.replace(RULES, data=DATA.model_copy(update={"skills": (*tier_1, *skills)}))
    sim = Simulation(GameState(), RngStreams.from_seed(3), rules, 1)
    create_character(sim, CHOICES)
    choose_class(sim, "sellsword")
    sim.state.skill_offers.clear()
    sim.state.level = level
    sim.state.class_id = class_id
    return sim


def _offered(sim: Simulation) -> set[str]:
    _offer_class_skills(sim)
    return set(sim.state.skill_offers[-1])


def test_d128_tier_2_offers_only_tier_2_skills_and_the_evolutions_own() -> None:
    assert _offered(_sim(TIER_2, 11, "swordmaster")) <= {"t2_a", "t2_b", "t2_c", "t2_evo"}
    seen: set[str] = set()
    for seed in range(12):
        sim = _sim(TIER_2, 11, "swordmaster")
        sim.rng = RngStreams.from_seed(seed)
        seen |= _offered(sim)
    assert "t2_evo" in seen and "t2_other_evo" not in seen


def test_d128_tier_1_never_sees_tier_2_skills() -> None:
    assert not _offered(_sim(TIER_2, 3)) & {s.id for s in TIER_2}


def test_d128_tier_2_falls_back_to_tier_1_once_its_list_runs_dry() -> None:
    sim = _sim(TIER_2, 13, "swordmaster")
    sim.state.skills.update({s: 1 for s in ("t2_a", "t2_b", "t2_c", "t2_evo")})
    offered = _offered(sim)
    tier_1 = {s.id for s in DATA.skills if s.tier == 1}
    assert offered and offered <= tier_1


def test_d128_shards_never_teach_evolution_skills() -> None:
    data = DATA.model_copy(update={"skills": (*DATA.skills, *TIER_2)})
    assert "t2_evo" not in data.shard_skills("iron", "rare")


@pytest.mark.parametrize(
    ("row", "message"),
    [
        ("evolution: nobody", "unknown evolution nobody"),
        ("evolution: emberblade", r"classes must be exactly \[sellsword\]"),
        ("evolution: swordmaster, tier: 1", "an evolution skill is Tier 2 or higher"),
    ],
)
def test_d128_evolution_skills_must_name_a_real_evolution_of_their_class(
    tmp_path: Path, row: str, message: str
) -> None:
    for f in (WORLD / "data").glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    classes = "[cutpurse]" if "emberblade" in row else "[sellsword]"
    tier = "" if "tier" in row else ", tier: 2"
    with (tmp_path / "skills.yaml").open("a", encoding="utf-8") as f:
        f.write(
            "- {id: t2_test, name: Test, form: strike, rarity: rare, pool: stamina, cost: 12, "
            f"classes: {classes}, {row}{tier}}}\n"
        )
    with pytest.raises(CanonError, match=message):
        load_data(tmp_path)
