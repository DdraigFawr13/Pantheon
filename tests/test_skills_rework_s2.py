"""Skills rework S2 (D-099, D-101; docs/specs/skills-rework.md): paths, picked once at level 5."""

import dataclasses

import pytest

from pantheon.engine.commands import choose_class, create_character
from pantheon.engine.paths import choose_path
from pantheon.engine.progression import level_up, offer_missed_picks
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState
from pantheon.engine.timeline import Rejected, Simulation
from pantheon.world.schemas import Evolution
from tests.engine.test_combat import RULES
from tests.engine.test_magic import CHOICES

DATA = RULES.data
HEXER_PATHS = ["malefic", "pactkeeper", "threadbinder"]
PATH_SKILLS = {s.id: s.path for s in DATA.skills if s.path}


def _new(class_id: str, seed: int = 3, rules=RULES) -> Simulation:  # type: ignore[no-untyped-def]
    sim = Simulation(GameState(), RngStreams.from_seed(seed), rules, 1)
    create_character(sim, CHOICES)
    choose_class(sim, class_id)
    return sim


def _events(sim: Simulation, start: int, kind: str) -> list[dict[str, object]]:
    return [p for k, p in sim.events[start:] if k == kind]


def _to_level(sim: Simulation, level: int) -> None:
    sim.state.level = level  # Straight to the level before the one under test.
    sim.state.skill_offers.clear()


def test_j2_path_offer_and_gated_picks() -> None:
    seen_path_skill = False
    for seed in range(12):
        sim = _new("hexer", seed)
        _to_level(sim, 4)
        start = len(sim.events)
        level_up(sim)
        assert sim.state.level == 5
        assert _events(sim, start, "path_offered") == [{"class": "hexer", "options": HEXER_PATHS}]
        assert sim.state.path_offers == HEXER_PATHS and sim.state.path is None
        assert sim.state.skill_offers == []  # The level-5 skill offer waits for the pick.
        with pytest.raises(Rejected, match="choose malefic or pactkeeper or threadbinder"):
            choose_path(sim, "reaper")
        choose_path(sim, "Threadbinder")
        assert sim.state.path == "threadbinder" and sim.state.path_offers == []
        assert sim.state.skill_offers  # The held-back offers (the helper skipped levels 1 and 3), made now.
        for options in sim.state.skill_offers:
            for skill_id in options:
                assert PATH_SKILLS.get(skill_id, "threadbinder") == "threadbinder", skill_id
                seen_path_skill |= skill_id in PATH_SKILLS
        with pytest.raises(Rejected, match="no path is on offer"):
            choose_path(sim, "malefic")
    assert seen_path_skill, "Cursed Doll or Return to Sender must be offerable after the pick"


def test_j2_old_save_offered() -> None:
    sim = _new("hexer")
    _to_level(sim, 8)  # A save already past level 5 with no path.
    assert sim.state.path is None
    start = len(sim.events)
    offer_missed_picks(sim)
    assert _events(sim, start, "path_offered") == [{"class": "hexer", "options": HEXER_PATHS}]
    n = len(sim.events)
    offer_missed_picks(sim)  # An open offer is not offered twice.
    assert not _events(sim, n, "path_offered")
    choose_path(sim, "malefic")
    offer_missed_picks(sim)  # And never again once chosen.
    assert not _events(sim, n, "path_offered") and sim.state.path == "malefic"


def test_j2_no_offer_below_five_or_for_a_class_without_paths() -> None:
    sim = _new("hexer")
    _to_level(sim, 3)
    start = len(sim.events)
    offer_missed_picks(sim)
    level_up(sim)
    assert sim.state.level == 4 and not _events(sim, start, "path_offered")
    none = _new("hexer")
    data = DATA.model_copy(
        update={"classes": tuple(c.model_copy(update={"paths": ()}) for c in DATA.classes)}
    )
    bare = _new("hexer", rules=dataclasses.replace(RULES, data=data))
    _to_level(bare, 4)
    level_up(bare)
    assert bare.state.level == 5 and bare.state.path_offers == [] and none.state.path is None


def test_s2_evolved_character_keeps_path_skills() -> None:
    blighter = Evolution(
        id="blighter", name="Blighter", from_class="hexer", primary="resolve", secondary="presence"
    )
    rules = dataclasses.replace(
        RULES, data=DATA.model_copy(update={"evolutions": (*DATA.evolutions, blighter)})
    )
    offered: set[str] = set()
    for seed in range(12):
        sim = _new("hexer", seed, rules)
        _to_level(sim, 4)
        level_up(sim)
        choose_path(sim, "threadbinder")
        sim.state.class_id = "blighter"  # Evolved: the path survives, the base class's skills still come.
        assert sim.state.path == "threadbinder"
        _to_level(sim, 6)
        level_up(sim)
        assert not sim.state.path_offers  # No second offer for an evolved class.
        for options in sim.state.skill_offers:
            offered |= set(options)
    assert offered & {"x_hexer_poppet", "x_hexer_knot_of_return"}
    assert not offered & {s for s, p in PATH_SKILLS.items() if p != "threadbinder"}


def test_s2_evolved_old_save_is_offered_its_base_classs_paths() -> None:
    blighter = Evolution(
        id="blighter", name="Blighter", from_class="hexer", primary="resolve", secondary="presence"
    )
    rules = dataclasses.replace(
        RULES, data=DATA.model_copy(update={"evolutions": (*DATA.evolutions, blighter)})
    )
    sim = _new("hexer", 3, rules)
    sim.state.class_id = "blighter"
    _to_level(sim, 11)
    offer_missed_picks(sim)
    assert sim.state.path_offers == HEXER_PATHS
