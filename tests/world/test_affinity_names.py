"""D-088: the owner renamed Tide to Water. Players read Water everywhere; saves and data keep the id `tide`."""

from pathlib import Path

import pytest

from pantheon.engine.branches import branch_of, branch_rule
from pantheon.engine.state import GameState
from pantheon.ui.cli.app import ledger_lines
from pantheon.ui.cli.words import skill_words
from pantheon.world.loader import CanonError, load_data
from tests.conftest import WORLD as CANON
from tests.world.test_data import WORLD

assert CANON.data is not None
DATA = CANON.data


def test_d088_tide_reads_as_water_and_other_affinities_keep_their_id() -> None:
    assert DATA.affinities.label("tide") == "Water"
    assert DATA.affinities.label("storm") == "Storm"
    assert "tide" in DATA.affinities.basic  # The id saves hold is unchanged.


def test_d088_skill_picks_branches_and_the_ledger_say_water() -> None:
    assert skill_words(GameState(), DATA, "mending_tide").startswith("Mend · Water · 10 mana")
    current = branch_of(DATA, "current")
    assert current is not None and branch_rule(current, DATA).startswith("Water Mend skills")
    lines = " ".join(ledger_lines([("affinity_raised", {"affinity": "tide", "rank": 1})], DATA))
    assert "water rank 1" in lines


def test_d088_no_player_facing_name_says_tide() -> None:
    talents = DATA.talents.talents if DATA.talents else ()
    named = [s.name for s in DATA.skills] + [t.name for t in talents]
    # Crimson Tide (D-098) is a Blood skill: the word is its own, not the Water affinity's old name.
    # Turn the Tide (D-180) and Recall the Tide (D-199), both approved by the owner by name, are about the
    # tide itself, not the affinity's name.
    own_word = {"Crimson Tide", "Turn the Tide", "Recall the Tide"}
    assert not [n for n in named if ("Tide" in n or "Tidal" in n) and n not in own_word]


def test_d088_the_loader_rejects_a_name_for_an_unknown_affinity(tmp_path: Path) -> None:
    for f in (WORLD / "data").glob("*.yaml"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    target = tmp_path / "affinities.yaml"
    text = target.read_text(encoding="utf-8")
    target.write_text(text.replace("names: {tide: Water}", "names: {tides: Water}"), encoding="utf-8")
    with pytest.raises(CanonError, match="a name for unknown affinity tides"):
        load_data(tmp_path)
