"""The danger script of MF13.S5a (D-240): it reads groups and pay rightly, and it plays."""

from __future__ import annotations

import importlib
import random
import sys
from pathlib import Path
from typing import Any

import pytest

from pantheon.engine.magic import bonuses

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
pytestmark = pytest.mark.usefixtures("uncounted")  # Held by their results, not by the lines they run.


@pytest.fixture
def danger(monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    for name in ("balance_sim", "balance_danger"):  # Another test may have loaded one by its path.
        monkeypatch.delitem(sys.modules, name, raising=False)
    found = importlib.import_module("balance_danger")
    monkeypatch.setitem(sys.modules, "balance_danger", found)
    return found


def fighter(danger: Any, rules: Any) -> Any:
    """A class character of the balance report, at its Level 5."""
    bench = danger.bench
    return bench.build(rules, bench.loadouts_for(rules.data, ["sellsword"])[0], 1).state


def test_a_group_is_read_as_it_is_written(danger: Any) -> None:
    foes = [("standard", 1), ("elite", 1), ("standard", 1), ("minion", 2)]
    assert danger.group_of(foes) == "M2+E1+2S1"
    assert sorted(danger.foes_in("M2+E1+2S1")) == sorted(foes)
    for level in danger.AT:  # Every level's fights are all of its fights, and none is too big.
        assert sum(danger.shares(level).values()) == pytest.approx(1)
        assert all(len(danger.foes_in(g)) <= 4 for g in danger.shares(level))


def test_a_standard_foe_one_tier_up_pays_as_an_elite(danger: Any) -> None:
    rules = danger.bench.load_rules()
    elite = danger.pay(rules, 8, "E1")
    assert danger.pay(rules, 8, "S2") < elite == danger.pay(rules, 8, "S2", villain=True)
    assert (danger.pay(rules, 8, "S2"), elite) == (466, 748)  # The numbers D-240 "S5a measured" gives.
    assert danger.pay(rules, 8, "2S2+E1") == 2 * 466 + 748
    for group in ("S1", "M2", "E2"):  # Nothing else moves.
        assert danger.pay(rules, 8, group) == danger.pay(rules, 8, group, villain=True)


def test_only_a_helpless_foe_is_easier_to_hit(danger: Any) -> None:
    rules = danger.bench.load_rules()
    now, then = rules, danger.opened(rules)
    sim = danger.rested(rules, fighter(danger, rules), 1)
    danger.bench._start(sim, danger.bench._foes(sim, ({"threat": "elite", "gap": 0},)))
    foe = sim.state.fight.foes[0]

    def more(condition: str) -> int:
        foe.conditions = {condition: 1}
        before, after = (
            sum(n for _, n in bonuses(sim.state, r.data, None, "attack", foe.id)) for r in (now, then)
        )
        return int(after - before)

    assert [more(c) for c in ("prone", "held", "blinded", "burning", "chilled")] == [10, 10, 10, 0, 0]


def test_it_plays_a_fight_and_a_rift(danger: Any) -> None:
    rules = danger.bench.load_rules()
    state = fighter(danger, rules)
    weak, strong = (danger.fight(g, danger.rested(rules, state, 1), 1) for g in ("M1", "2S2"))
    assert weak["wins"] == 100 and weak["lost"] < strong["lost"]
    assert weak == danger.fight("M1", danger.rested(rules, state, 1), 1)  # The same seed, the same fight.
    ran = danger.rift_run(rules, (("M1",), "M1", "M1"), 5, 1, state)
    assert ran["wins"] == 100 and ran["turns"] >= 2 and ran["xp"] % danger.pay(rules, 5, "M1") == 0
    assert danger.best_move(_begun(danger, rules, state), random.Random(1))["move"] in ("attack", "guard")


def _begun(danger: Any, rules: Any, state: Any) -> Any:
    sim = danger.rested(rules, state, 1)
    danger.bench._start(sim, danger.bench._foes(sim, ({"threat": "minion", "gap": 0},)))
    return sim
