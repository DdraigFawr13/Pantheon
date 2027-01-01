"""GAME-04: data tables load, cross-reference, and agree with the prose rulebook."""

import re
from pathlib import Path

import pytest

from pantheon.world import adapted
from pantheon.world.loader import CanonError, World, load_data
from pantheon.world.yamlio import read_yaml

ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / "world"
# The skills MF7 adds (D-216): each slice's own tests count its own, so no older count here holds them.
ADAPTED = {row["id"] for file in adapted.read(WORLD / "data" / "adapted") for row in file.skills}
PROMISED = {  # The skills whose old promises have rules now (D-218).
    c.id for file in adapted.read(WORLD / "data" / "adapted") if file.slice == "promises" for c in file.changes
}


def _text(name: str) -> str:
    return (WORLD / name).read_text(encoding="utf-8")


def test_data_tables_load(world: World) -> None:
    data = world.data
    assert data is not None
    assert len(data.gods) == 7
    later = set(data.affinities.later)  # Those of MF15 (D-247) that are built.
    assert len(set(data.affinities.basic) - later) == 15
    assert len(set(data.affinities.rare) - later) + data.affinities.sealed_rare_slots == 5
    assert len(data.classes) == 25  # D-042
    assert len(data.peoples) == 8  # D-285
    assert len(data.professions.all()) == 15


def test_data_names_match_the_prose() -> None:
    data = load_data(WORLD / "data")
    rules, pantheon, peoples = _text("power_tiers.md"), _text("pantheon.md"), _text("peoples.md")
    missing = [a for a in data.affinities.all_named() if data.affinities.label(a) not in rules]
    missing += [c.name for c in data.classes if c.name not in rules]
    missing += [o.name for o in data.oaths if o.name not in rules]
    missing += [p.capitalize() for p in data.professions.all() if p.capitalize() not in rules]
    missing += [g.name for g in data.gods if g.name not in pantheon]
    missing += [p.name for p in data.peoples if p.name not in peoples]
    assert missing == []


def test_broken_reference_fails(tmp_path: Path) -> None:
    for f in (WORLD / "data").glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    oaths = tmp_path / "oaths.yaml"
    oaths.write_text(
        oaths.read_text(encoding="utf-8").replace("affinity: mind", "affinity: fate"), encoding="utf-8"
    )
    with pytest.raises(CanonError, match="unknown affinity fate"):
        load_data(tmp_path)


# The nine fight traits the engine runs (D-045). Their numbers live in combat.yaml; the canon trait text in
# classes.yaml must say the same numbers (design audit 2026-11-06 F13). Hexer's damage cut is an assumed extra.
_TRAIT_NUMBER = re.compile(r"\d+")


def _numbers(value: object) -> set[int]:
    if isinstance(value, bool):
        return set()
    if isinstance(value, int):
        return {abs(value)}
    if isinstance(value, dict):
        return set().union(*(_numbers(v) for v in value.values())) if value else set()
    if isinstance(value, list):
        return set().union(*(_numbers(v) for v in value)) if value else set()
    return set()


def test_eng13_trait_text_numbers_match_combat_data() -> None:
    evolved = read_yaml(_text("data/evolutions.yaml"))  # Evolved classes have their own rows (D-117).
    rows = {c["id"]: c for c in (*read_yaml(_text("data/classes.yaml")), *evolved)}
    classes = {k: c["trait"] for k, c in rows.items()}
    traits = read_yaml(_text("data/combat.yaml"))["traits"]
    mismatched = {}
    for class_id, entry in traits.items():
        assert classes[class_id].startswith(entry["name"] + ":"), class_id
        said = {int(n) for n in _TRAIT_NUMBER.findall(classes[class_id])}
        fuse = rows[class_id].get("fragments_to_fuse")  # Kitcraft's fusing half lives in classes.yaml.
        if fuse is not None:
            said -= {fuse, 3}  # "from <fuse> fragments instead of 3", the default (power_tiers.md Shards).
        if not said <= _numbers(entry):
            mismatched[class_id] = sorted(said - _numbers(entry))
    assert mismatched == {}


_COIN_CP = {"cp": 1, "sp": 100, "gp": 10_000}  # The x10 coin ladder (D-150).


def _price_list() -> dict[str, int]:
    """world/economy.md's price table: the home of every price (design audit 2026-11-06 F16)."""
    prices = {}
    for name, price in re.findall(r"^\| ([^|]+?) \| (\d+ (?:cp|sp|gp)) \|$", _text("economy.md"), re.M):
        amount, coin = price.split()
        key = re.sub(r"[^a-z0-9]+", " ", re.sub(r"\(common\)", "", name.lower())).strip()
        prices[key] = int(amount) * _COIN_CP[coin]
    return prices


def test_eng09_item_prices_and_tonic_heal_match_their_homes() -> None:
    prices = _price_list()
    items = read_yaml(_text("data/items.yaml"))
    wrong = {}
    for item in items:
        if item.get("oath_item"):  # Bound to an Oath, never sold, so it has no market price (D-059).
            assert item["value_cp"] == 0, item["id"]
            continue
        if item.get("keepsake"):  # From a past character's grave, never sold (D-179).
            assert item["value_cp"] == 0, item["id"]
            continue
        key = re.sub(r"[^a-z0-9]+", " ", item["name"].lower()).strip()
        if prices.get(key) != item["value_cp"]:
            wrong[item["id"]] = (item["value_cp"], prices.get(key))
    assert wrong == {}
    tonic = next(i for i in items if i["id"] == "healing_tonic")
    assert tonic["heal_percent"] == read_yaml(_text("data/rewards.yaml"))["heal_percent"]["aid"]


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("form: bolt, rarity: common", "rarity: common", "skill spark_bolt: no form"),
        ("affinity: storm, form: bolt, rarity: common", "affinity: fate, form: bolt, rarity: common", "unknown affinity fate"),
        ("classes: [arcanist, hexer]", "classes: [arcanist, bard]", "unknown class bard"),
        ("cost: 10, classes: [arcanist, cantor, seer", "cost: 0, classes: [arcanist, cantor, seer", "a pool needs a cost"),
    ],
)
def test_d058_skills_need_known_forms_affinities_and_classes(
    tmp_path: Path, old: str, new: str, message: str
) -> None:
    """Magic S1: every canon skill has a form, and its affinity and classes exist (Build rules)."""
    for f in (WORLD / "data").glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    skills = tmp_path / "skills.yaml"
    text = skills.read_text(encoding="utf-8")
    assert old in text
    skills.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(CanonError, match=message):
        load_data(tmp_path)


def test_d058_every_form_has_a_rule_and_conditions_name_known_affinities(tmp_path: Path) -> None:
    for f in (WORLD / "data").glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    forms = tmp_path / "forms.yaml"
    forms.write_text(forms.read_text(encoding="utf-8").replace("- {id: shape, move: none}\n", ""), encoding="utf-8")
    with pytest.raises(CanonError, match="forms: no rule for shape"):
        load_data(tmp_path)
    forms.write_text((WORLD / "data" / "forms.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    conditions = tmp_path / "conditions.yaml"
    conditions.write_text(conditions.read_text(encoding="utf-8").replace("binding]", "fate]"), encoding="utf-8")
    with pytest.raises(CanonError, match="condition held: unknown affinity fate"):
        load_data(tmp_path)


def test_d078_elements_name_known_affinities_conditions_and_never_weak_and_resistant(tmp_path: Path) -> None:
    for f in (WORLD / "data").glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    elements = tmp_path / "elements.yaml"
    original = elements.read_text(encoding="utf-8")
    for old, new, problem in (
        ("flame: {weak_to: [frost,", "flame: {weak_to: [glass,", "elements flame: unknown affinity glass"),
        ("resists: [flame]}", "resists: [frost]}", "elements flame: weak to and resists frost"),
        ("condition: burning,", "condition: soaked,", "pair shatter: unknown condition soaked"),
    ):
        elements.write_text(original.replace(old, new, 1), encoding="utf-8")
        with pytest.raises(CanonError, match=problem):
            load_data(tmp_path)


def test_mf7_no_two_slices_name_the_same_condition() -> None:
    ids = [c.id for c in load_data(WORLD / "data").conditions]
    assert len(ids) == len(set(ids))
