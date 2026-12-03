"""WLD-01 and WLD-04: every canon file loads and validates; a malformed file fails."""

import shutil
from pathlib import Path

import pytest

from pantheon.world.loader import CanonError, World, load_data, load_world

DATA_DIR = Path(__file__).resolve().parents[2] / "world" / "data"

ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / "world"
BAD = ROOT / "tests" / "fixtures" / "world_bad"


def test_wld01_every_world_file_loads(world: World) -> None:
    assert len(world.lore) >= 15
    assert len({e.id for e in world.lore}) == len(world.lore)


def test_wld01_secret_and_sealed_entries_have_gates(world: World) -> None:
    hidden = [e for e in world.lore if e.visibility == "secret"]
    assert hidden
    assert all(e.gate is not None for e in hidden)
    sealed = [e for e in world.lore if e.path.parts[-2] == "sealed"]
    assert sealed
    assert all(e.visibility == "secret" for e in sealed)


def test_wld01_public_entries_have_no_gate(world: World) -> None:
    assert all(e.reveal_gate is None for e in world.lore if e.visibility == "public")


EXPECTED = {
    "bad_gate.md": "reveal_gate does not parse",
    "bad_visibility.md": "visibility",
    "missing_id.md": "id",
    "no_frontmatter.md": "missing YAML frontmatter",
    "secret_without_gate.md": "secret entries need a reveal_gate",
}


def test_wld01_every_bad_fixture_has_an_expected_message() -> None:
    assert sorted(EXPECTED) == sorted(p.name for p in BAD.glob("*.md"))


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_wld01_malformed_files_fail(name: str, tmp_path: Path) -> None:
    (tmp_path / name).write_text((BAD / name).read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(CanonError, match=EXPECTED[name]):
        load_world(tmp_path)


def _names(cell: str) -> str:
    return cell.replace("**", "").strip().removeprefix("The ").lower()


def test_regions_match_geography(world: World) -> None:
    import re

    assert world.data is not None
    text = (WORLD / "geography.md").read_text(encoding="utf-8")

    def rows(heading: str) -> list[list[str]]:
        body = text.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
        cells = [[c.strip() for c in line.strip("|").split("|")] for line in body.splitlines() if "|" in line]
        return [r for r in cells[2:] if not re.fullmatch(r"-+", r[0])]  # Past the header and the rule.

    regions = {_names(r.name): r for r in world.data.regions.regions}
    assert {_names(r[0]) for r in rows("Regions")} == set(regions)
    assert regions["ford reaches"].tier_cap == 3
    places = {_names(p.name): p for p in world.data.regions.places}
    table = rows("Key locations")
    assert {_names(r[0]) for r in table} == set(places)
    for name, region, _note in table:
        if name == "The Long Wall":  # Its region is "Hale-Ironmarch border": not a region (G-40).
            continue
        listed = world.data.regions.region_of(places[_names(name)].region)
        assert listed is not None and _names(listed.name) == _names(region)
    pell = world.data.regions.notables[0]  # geography.md's one named Tier 3; the rest are D-124's townsfolk.
    assert (pell.name, pell.tier, pell.place) == ("Edric Pell", 3, "cinder_ford")
    assert all(n.tier <= 3 and n.place == "cinder_ford" for n in world.data.regions.notables)


def test_d059_god_factions_must_match_factions_yaml(tmp_path: Path) -> None:
    """A9: a god speaks for the factions that list it; gods.yaml and factions.yaml may not disagree."""
    folder = tmp_path / "data"
    shutil.copytree(DATA_DIR, folder)
    gods = folder / "gods.yaml"
    gods.write_text(gods.read_text(encoding="utf-8").replace("[harbors, underlanes]", "[harbors]"), encoding="utf-8")
    with pytest.raises(CanonError, match=r"god drovash: factions \['harbors'\] but factions.yaml lists"):
        load_data(folder)
