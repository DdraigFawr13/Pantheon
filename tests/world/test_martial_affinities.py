"""MA.S3: martial skills on every affinity (spec affinity-magic.md J5; owner's round questions-martial-1)."""

import shutil
from pathlib import Path

import pytest

from pantheon.world.loader import CanonError, load_data
from tests.conftest import WORLD as CANON
from tests.world.test_data import WORLD

assert CANON.data is not None
DATA = CANON.data
NAMED = (*DATA.affinities.basic, *DATA.affinities.rare)
MARTIAL_FORMS = ("strike", "guard", "move")


def _learnable(skill) -> bool:  # type: ignore[no-untyped-def]
    return not skill.cut and skill.path is None and skill.evolution is None


def test_mas3_every_affinity_has_three_martial() -> None:
    """Every named affinity has at least 3 Common Strike, Guard or Move skills, its own or mapped (J5)."""
    mapping = DATA.martial_affinities
    for name in NAMED:
        count = sum(
            1
            for s in DATA.skills
            if s.form in MARTIAL_FORMS
            and s.rarity == "common"
            and _learnable(s)
            and (s.affinity == name or (s.affinity is None and name in mapping.get(s.id, ())))
        )
        assert count >= 3, f"{name}: {count} Common martial skills"


def test_mas3_every_learnable_martial_skill_is_mapped() -> None:
    """Every learnable martial skill with no affinity names 1 or 2 affinities, before those of MF15; path and evolution skills
    are not learnable on the affinity rules and stay unmapped (Assumed, D-140)."""
    plain = {s.id for s in DATA.skills if s.affinity is None and s.form in MARTIAL_FORMS and _learnable(s)}
    assert set(DATA.martial_affinities) == plain
    assert len(plain) == 59  # Counted 2026-12-13: 32 Common, 19 Uncommon, 8 Rare.
    for skill, names in DATA.martial_affinities.items():
        assert 1 <= len(set(names) - set(DATA.affinities.later)) <= 2 and len(set(names)) == len(names), skill
        assert set(names) <= set(NAMED), skill


def test_mas3_new_martial_skills_are_elemental() -> None:
    """The 11 new Common skills: stamina, one signature of their own affinity, no class (owner, 2026-12-14)."""
    new = {
        "frostbite_cut": "frost", "thunderclap_kick": "storm", "ironhand_wrench": "iron",
        "thornbark_guard": "growth", "lifebloom_guard": "life", "witherhand_blow": "death",
        "mindsight_parry": "mind", "bellsong_blow": "song", "chainbound_parry": "binding",
        "bloodletting_cut": "blood", "ghostpalm_strike": "spirit",
    }  # fmt: skip
    skills = {s.id: s for s in DATA.skills}
    for skill_id, name in new.items():
        s = skills[skill_id]
        assert (s.affinity, s.rarity, s.pool, s.cost, s.classes) == (name, "common", "stamina", 10, ())
        assert s.form in MARTIAL_FORMS and len(s.effects) == 1
        assert DATA.effect_of(s.effects[0]).affinity == name  # type: ignore[union-attr]
        assert skill_id in DATA.shard_skills(name, "common")


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("no_such_skill: [iron]", "martial_affinities: no_such_skill is not a martial skill with no affinity"),
        ("ember_brand: [flame]", "martial_affinities: ember_brand is not a martial skill with no affinity"),
        ("heavy_cut: [rust]", "martial_affinities: heavy_cut names unknown affinity rust"),
        ("heavy_cut: [iron, blood, death]", "martial_affinities: heavy_cut must name 1 or 2 different affinities"),
        ("heavy_cut: [iron, iron]", "martial_affinities: heavy_cut must name 1 or 2 different affinities"),
    ],
)
def test_mas3_mapping_is_checked(tmp_path: Path, line: str, message: str) -> None:
    folder = tmp_path / "data"
    shutil.copytree(WORLD / "data", folder)
    path = folder / "martial_affinities.yaml"
    path.write_text(path.read_text(encoding="utf-8") + "\n" + line + "\n", encoding="utf-8")
    if line.startswith("heavy_cut"):  # Replace the real row rather than repeat the key.
        text = "\n".join(r for r in path.read_text(encoding="utf-8").splitlines() if not r.startswith("heavy_cut: [iron, blood]"))
        path.write_text(text + "\n", encoding="utf-8")
    with pytest.raises(CanonError, match=message.replace("[", r"\[")):
        load_data(folder)
