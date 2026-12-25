"""The balance report over MF7 plays what it says it does (S10, D-216; `scripts/balance_adapted.py`)."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import pytest

from pantheon.world.yamlio import read_yaml

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.usefixtures("uncounted")  # Held by their results, not by the lines they run.
# With no use in a fight, or none for a character alone; S1's five are in `D-216`, "S1 as built".
NO_KIT = {
    "animal_gift", "marching_song", "hidden_room", "spirit_helper", "host_a_teacher", "call_them_back",
}  # fmt: skip


@pytest.fixture
def report(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    return importlib.import_module("balance_adapted")


def test_every_ability_with_a_use_in_a_fight_is_played(report: Any) -> None:
    text = (ROOT / "docs/specs/pathfinder/abilities.yaml").read_text(encoding="utf-8")
    skills = {r["id"] for r in read_yaml(text) if r["form"] != "talent" and r["slice"] != "S1"}
    played = {s for kit in report.EVERY.values() for s in kit.skills}
    assert skills - played == NO_KIT


def test_a_mix_is_found_again_by_its_name_and_wins(report: Any) -> None:
    rules = report.bench.load_rules()
    made = report.mix(["spirit", "growth", "song"], report.opens(["growth", "song", "spirit"]))
    again = report.find(made.name)
    assert (again.name, again.skills) == (made.name, made.skills)
    assert {"thorn_spray", "four_seasons", "set_them_off"} <= set(made.skills)
    assert report._wins(rules, again, range(1, 6), ["3 minions"], None) == {"3 minions": 5}
