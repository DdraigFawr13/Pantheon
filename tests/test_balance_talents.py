"""The fight Talents' balance report plays every Talent it judges (MT.S2, D-197)."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def found(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in (
        "balance_sim",
        "balance_kits",
        "balance_talents",
    ):  # Another test may have loaded one by its path.
        monkeypatch.delitem(sys.modules, name, raising=False)
    return importlib.import_module("balance_talents")


def test_d197_the_report_covers_every_fight_talent_and_calls_on_each(found: Any, monkeypatch: Any) -> None:
    rules = found.bench.load_rules()
    judged = {r.talent: r for r in found.ROWS if r.talent and not r.older}
    kinds = {"once", "jump", "shade", "second_wind", "foresight", "wild", "held_spell", "two_rivers"}
    kinds |= {t.kind for t in rules.data.talents.talents if t.kind.startswith(("own_", "join_"))}  # MP3.S13.
    listed = {t.id: t for t in rules.data.talents.talents if t.kind in kinds}
    assert set(listed) - set(judged) == {"open_hand", "quiet_exit"} and set(judged) <= set(listed)

    used: set[str] = set()
    play = found.bench.fight_once

    def watched(sim: Any, *args: Any) -> Any:
        got = play(sim, *args)
        used.update(e[1]["talent"] for e in sim.events if e[0] == "talent_used")
        return got

    monkeypatch.setattr(found.bench, "fight_once", watched)
    monkeypatch.setattr(found, "FIGHTS", found.FIGHTS[1:2])
    called = {
        i: r for i, r in judged.items() if listed[i].kind in ("once", "held_spell", "own_heal", "join_again")
    }
    for row in called.values():
        found.measure(rules, row, 5)
    assert used == set(called)


def test_d197_a_talent_that_wins_too_much_is_named(found: Any) -> None:
    assert found.verdict(0.13, 0.07) == "wins too much" and found.verdict(0.11, 0.07) == "ok"
