"""D-087: M3.5 Tier 1 class skills, batch 1, and the class affinity that opens at class choice."""

from pathlib import Path

import pytest

from pantheon.engine.commands import choose_class, create_character
from pantheon.engine.progression import offer_missed_picks
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Simulation
from pantheon.ui.cli.words import skill_words
from pantheon.world.loader import CanonError, load_data
from tests.engine.test_combat import RULES
from tests.engine.test_magic import CHOICES
from tests.world.test_data import WORLD

BATCH = ("sellsword", "cutpurse", "elementalist", "votary", "hexer")
BATCH_2 = ("warden", "reaver", "wayfinder", "cantor", "arcanist")  # D-090
BATCH_3 = ("spellblade", "wildblood", "seer", "inquisitor", "fistsworn")  # D-093
BATCH_4 = ("oathknight", "marshal", "riftwalker", "gravewalker", "greenwarden")  # D-095
BATCH_5 = ("wildkin", "skinchanger", "hearthwright", "runesmith", "gearwright")  # D-097
OPENS = {
    "sellsword": "iron",
    "cutpurse": "shadow",
    "votary": "life",
    "hexer": "binding",
    "warden": "stone",
    "reaver": "blood",
    "wayfinder": "wind",
    "cantor": "song",
    "arcanist": "space",
    "spellblade": "flame",
    "wildblood": "storm",
    "seer": "mind",
    "inquisitor": "light",
    "fistsworn": "wind",
    "oathknight": "light",
    "marshal": "iron",
    "riftwalker": "space",
    "gravewalker": "death",
    "greenwarden": "growth",
    "wildkin": "beast",
    "skinchanger": "beast",
    "hearthwright": "flame",
    "runesmith": "iron",
    "gearwright": "storm",
}
ELEMENTS = ("flame", "frost", "storm", "stone", "wind", "tide")
PICKS_PER_TIER = 5  # Levels 1, 3, 5, 7 and 9 (world/power_tiers.md, Skill picks).


def _new(class_id: str, seed: int = 3) -> Simulation:
    sim = Simulation(GameState(), RngStreams.from_seed(seed), RULES, 1)
    create_character(sim, CHOICES)
    choose_class(sim, class_id)
    return sim


@pytest.mark.parametrize("class_id", sorted(OPENS))
def test_d087_choosing_a_class_opens_its_affinity_and_offers_its_skills(class_id: str) -> None:
    sim = _new(class_id)
    affinity = OPENS[class_id]
    assert sim.state.affinities.get(affinity) == 1
    offered = [s for s in RULES.data.skills if s.id in sim.state.skill_offers[0]]
    assert len(offered) == 3 and all(class_id in s.classes for s in offered)


def test_d087_a_hexer_gets_binding_though_no_people_grants_it() -> None:
    sim = _new("hexer")
    assert sim.state.affinities.get("binding") == 1  # A rare affinity (world/data/affinities.yaml).


def test_d087_a_save_from_before_gets_its_class_affinity_at_the_next_turn_start() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(3), RULES, 1)
    create_character(sim, CHOICES)
    sim.emit("class_chosen", {"class_id": "votary"})  # An old save: the class came with no affinity.
    assert not sim.state.affinities.get("life") and not sim.state.skill_offers
    offer_missed_picks(sim)
    assert sim.state.affinities.get("life") == 1
    assert len(sim.state.skill_offers) == 1  # The Level 1 pick it missed.
    offer_missed_picks(sim)
    assert sim.state.affinities.get("life") == 1 and len(sim.state.skill_offers) == 1  # Once.


def test_d087_a_class_without_an_affinity_opens_none() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(3), RULES, 1)
    create_character(sim, CHOICES)
    before = dict(sim.state.affinities)
    choose_class(sim, "elementalist")  # It attunes elements instead (D-097).
    assert sim.state.affinities == before


@pytest.mark.parametrize("class_id", sorted(OPENS))
def test_d087_each_batch_class_fills_every_tier_one_pick_from_its_own_affinity(class_id: str) -> None:
    mine = [s for s in RULES.data.skills if class_id in s.classes and s.affinity in (None, OPENS[class_id])]
    assert len(mine) >= PICKS_PER_TIER + 2  # Three to choose from even at the fifth pick.


@pytest.mark.parametrize("element", ELEMENTS)
def test_d087_an_elementalist_has_four_skills_in_every_element_it_can_attune(element: str) -> None:
    mine = [s for s in RULES.data.skills if "elementalist" in s.classes and s.affinity == element]
    assert len(mine) >= 4


def test_d087_every_batch_skill_has_a_blurb_and_the_pick_shows_it() -> None:
    batch = [
        s for s in RULES.data.skills if s.blurb and s.tier == 1
    ]  # Tier 2 counts: test_tier2_skills (D-128)
    # Batches 1 (50, D-087), 2 (36, D-090), 3 (26, D-093), 4 (26, D-095) and 5 (21, D-097), plus the
    # affinity ruleset's 11 elemental martial skills (MA.S3, D-140).
    assert len(batch) == 170
    shown = skill_words(_new("cutpurse").state, RULES.data, "pick_the_dark")
    assert shown.endswith("Shadow slides into a lock or under a latch and turns it from inside.")
    assert "Outside fights: open, cross." in shown


@pytest.mark.parametrize(
    ("file", "old", "new", "message"),
    [
        (
            "skills.yaml",
            "{id: heavy_cut, name: Heavy Cut, form: strike",
            "{id: heavy_cut, name: Heavy Cut, form: bolt",
            "a no-affinity bolt skill uses mana, not stamina",
        ),
        ("classes.yaml", "  affinity: shadow\n", "  affinity: smoke\n", "unknown affinity smoke"),
    ],
)
def test_d087_the_loader_rejects_a_spell_form_without_an_affinity_and_an_unknown_class_affinity(
    tmp_path: Path, file: str, old: str, new: str, message: str
) -> None:
    for f in (WORLD / "data").glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    target = tmp_path / file
    text = target.read_text(encoding="utf-8")
    assert old in text
    target.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(CanonError, match=message):
        load_data(tmp_path)


def test_d087_batch_classes_are_the_ones_with_skills_and_affinities() -> None:
    assert {c.id for c in RULES.data.classes if c.affinity} == set(OPENS)
    batches = BATCH + BATCH_2 + BATCH_3 + BATCH_4 + BATCH_5
    assert all(any(c in s.classes for s in RULES.data.skills) for c in batches)
