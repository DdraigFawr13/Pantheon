"""D-059, D-060: Oaths as earned blessings (docs/specs/oaths.md). S1: the new opening."""

from pathlib import Path

import pytest
from rich.console import Console

from pantheon.config import load_config
from pantheon.engine.calendar import pass_time
from pantheon.engine.commands import CharacterChoices, create_character
from pantheon.engine.rng import RngStreams
from pantheon.engine.state import GameState, replay
from pantheon.engine.timeline import Rejected, Rules, Simulation
from pantheon.engine.tools import resolve_offer
from pantheon.narrator.assemble import assemble, prompt_lore_ids
from pantheon.storage.db import Database
from pantheon.ui.cli.app import OPENING_INPUT, create_timeline, sheet
from tests.conftest import WORLD

assert WORLD.data is not None
RULES = Rules(WORLD.data, {k: f.set_by for k, f in WORLD.flags.items()})
CHOICES = CharacterChoices(
    name="Wren",
    people="saltborn",
    origin="toll_ferry_orphan",
    age=20,
    flaw="Hoards small objects",
    debt="A name owed",
    stats={"vigor": 30, "agility": 27, "intellect": 24, "resolve": 20, "presence": 18},
)


def test_d059_new_character_starts_level_one_without_an_oath(tmp_path: Path) -> None:
    config = load_config(tmp_path / "none.toml")
    with Database.open(tmp_path / "g.db") as db:
        tid = create_timeline(db, WORLD, config, 7, Console(quiet=True))
        assert db.load_state(tid) == GameState()
        assert db.events(tid) == []
    sim = Simulation(GameState(), RngStreams.from_seed(7), RULES, 0)
    create_character(sim, CHOICES)
    types = [t for t, _ in sim.events]
    assert "opening_gods_drawn" not in types and "oath_offered" not in types
    assert types[:2] == ["character_created", "awakened"]
    assert sim.events[1][1] == {"level": 1}
    state = sim.state
    assert state.level == 1 and state.oaths == [] and state.offers == []
    assert state.awakened and state.offer_resolved
    assert state.needs_class
    assert "unwritten_path" not in state.flags
    assert replay(sim.events) == state
    with pytest.raises(Rejected, match=r"^there is no Dual Offer$"):
        resolve_offer(Simulation(state, sim.rng, RULES, 1), "refuse")
    system, messages = assemble(state, WORLD, [], OPENING_INPUT)
    prompt = "".join(b["text"] for b in system) + str(messages)
    assert "Dual Offer" not in prompt
    later = Simulation(state, sim.rng, RULES, 1)
    pass_time(later, 30 * 1440, "days", "a month with no Oath")
    assert "unwritten_path" not in later.state.flags and later.state.oaths == []


def test_d059_a_config_that_still_names_opening_gods_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text('[gameplay]\nopening_gods = ["kaul", "hurrow"]\n', encoding="utf-8")
    config = load_config(path)
    assert not hasattr(config, "opening_gods")
    with Database.open(tmp_path / "g.db") as db:
        tid = create_timeline(db, WORLD, config, 7, Console(quiet=True))
        assert db.events(tid) == []


def test_d059_the_opening_lore_stays_until_the_first_scene_and_the_sheet_is_the_ledger() -> None:
    sim = Simulation(GameState(), RngStreams.from_seed(7), RULES, 0)
    create_character(sim, CHOICES)
    assert "protagonist_seed" in prompt_lore_ids(sim.state)
    assert sheet(sim.state, WORLD).title == "The Ledger"
    sim.emit("actions_suggested", {"actions": [{"label": "Climb out"}]})
    assert "protagonist_seed" not in prompt_lore_ids(sim.state)
